"""Read what is known about the players of a team before a game, from the database and the raw players table."""

from dataclasses import dataclass, field, replace
from datetime import datetime

import pandas as pd
import psycopg

import queries
from ai.training.play_classifier import CHANCE_TYPES
from config import DataViewSettings, GameDataSchema
from db import connect, read_frame
from errors import GameNotFoundError
from features.expected_rotation import OPPONENT_SEASONS, Position, points_allowed, position_shares
from features.opening_squads import SQUAD_TYPES, by_team
from features.usual_rotation import ROSTER_TEAM_GAMES
from preparation.raw_data_service import RawDataService
from settings import DatabaseSettings

# An injury report counts for a team on a day when it is from the 10 days before. The All-Star break is shorter.
REPORT_DAYS = 10


@dataclass(frozen=True)
class PlayerFacts:
    """The name, the birth date and the position flag of each player, from the raw players table."""

    names: dict[str, str]
    birth_dates: dict[str, pd.Timestamp]
    flag_positions: dict[str, str]
    # The share of guard, forward and centre of each player.
    positions: dict[str, Position] = field(default_factory=dict)


@dataclass(frozen=True)
class GameRoster:
    """The listed players of a team for a game.

    played holds the games of each player on days before the game, oldest first. injuries holds the line of each
    player of the last injury report. team_days holds the days of the last games of the team in the season.
    """

    game_id: str
    team_id: str
    day: pd.Timestamp
    season_start: int
    home: bool
    player_ids: list[str]
    played: dict[str, pd.DataFrame]
    injuries: dict[str, dict]
    report_time: datetime | None
    facts: PlayerFacts
    team_days: list[pd.Timestamp]
    # The players that the coach adds. The rules of the list and of the absences do not count for them.
    joined: frozenset[str] = frozenset()
    # The chance to play of each player, from the classifier. A roster for a trade has none.
    chances: dict[str, float] = field(default_factory=dict)
    # Above 1 when the opponent allows many points. A roster for a trade has no opponent.
    opponent_factor: float = 1.0

    def missed_games(self, player_id: str) -> int:
        """Return the number of games in a row that the team played without him, up to the last 10."""
        if player_id not in self.played:
            return 0
        last = self.played[player_id]["game_date"].iloc[-1]
        return sum(day > last for day in self.team_days)


def flag_position(row: pd.Series) -> str:
    if row["center"] == 1:
        return "C"
    if row["forward"] == 1:
        return "F"
    if row["guard"] == 1:
        return "G"
    return "F"


class PlayerReader:
    """Read the players of one game of the last season.

    The list uses only what is known before the game: the players whose last game before the game was for the team and
    one of its last 10 games, and the players of the injury report of the team. The game needs no box score, so a game
    of the schedule that is not played yet works.
    """

    def __init__(
        self,
        game_data_schema: GameDataSchema,
        data_view_settings: DataViewSettings,
        database: DatabaseSettings,
        raw_data_service: RawDataService,
    ) -> None:
        self._settings = data_view_settings
        self._database = database
        self._raw_data = raw_data_service
        self._games_dtypes = game_data_schema.games
        self._schedule_dtypes = game_data_schema.schedule
        self._injury_dtypes = game_data_schema.injury_reports
        self._player_games_dtypes = {
            **game_data_schema.player_games,
            "game_date": "datetime64[ns]",
            "season_start": "int64",
        }

    def roster(self, team_id: str, game_id: str, joining: tuple[str, ...] = ()) -> GameRoster:
        """Return the listed players. joining holds players to add, and only the ones who played this season count."""
        with connect(self._database) as conn:
            game = self._find_game(conn, team_id, game_id)
            injuries = read_frame(conn, queries.GAME_TEAM_INJURIES, (game_id, team_id), self._injury_dtypes)
            home = game["home_team_id"] == team_id
            roster = self._read_roster(conn, team_id, game, injuries, home=home, joining=joining)
            chances = read_frame(conn, queries.GAME_TEAM_CHANCES, (game_id, team_id), CHANCE_TYPES)
            season = game["season_start"]
            before = read_frame(
                conn, queries.GAMES_BEFORE_DAY, (season - OPPONENT_SEASONS, game["game_date"]), self._games_dtypes
            )
            return replace(
                roster,
                chances=dict(zip(chances["player_id"], chances["chance"], strict=True)),
                opponent_factor=points_allowed(before).factor(game["away_team_id" if home else "home_team_id"], season),
            )

    def roster_on_day_of(self, team_id: str, our_team_id: str, game_id: str) -> GameRoster:
        """Return the players of any team on the day of a game of our team, for a trade.

        The injury report is the latest one of the team known on that day. The home court does not count: every team is
        read as an away team, so 2 teams compare in the same way.
        """
        with connect(self._database) as conn:
            game = self._find_game(conn, our_team_id, game_id)
            day = game["game_date"]
            injuries = read_frame(
                conn, queries.TEAM_LATEST_INJURIES, (team_id, team_id, day, day, REPORT_DAYS), self._injury_dtypes
            )
            return self._read_roster(conn, team_id, game, injuries, home=False)

    def _read_roster(
        self,
        conn: psycopg.Connection,
        team_id: str,
        game: pd.Series,
        injuries: pd.DataFrame,
        *,
        home: bool,
        joining: tuple[str, ...] = (),
    ) -> GameRoster:
        """Read the listed players of a team on the day of the game. The injuries are the lines of its report."""
        day = game["game_date"]
        # A player who is out stays in the list with his status.
        listed = read_frame(
            conn,
            queries.TEAM_RECENT_PLAYER_IDS,
            (team_id, team_id, day, ROSTER_TEAM_GAMES, day, team_id),
            self._player_games_dtypes,
        )
        team_days = read_frame(
            conn,
            queries.TEAM_RECENT_DAYS,
            (team_id, team_id, game["season_start"], day, ROSTER_TEAM_GAMES),
            {"game_date": self._player_games_dtypes["game_date"]},
        )
        names = set(listed["player_id"])
        if team_days.empty:
            # Before the first game of a season, the last games are from before the summer.
            squads = by_team(read_frame(conn, queries.OPENING_SQUADS, (game["season_start"],), SQUAD_TYPES))
            names = squads.get((team_id, game["season_start"]), names)
        own = {*names, *injuries["person_id"]}
        games = read_frame(
            conn, queries.PLAYERS_EARLIER_GAMES, (sorted(own | set(joining)), day), self._player_games_dtypes
        )
        of_season = games[(games["season_start"] == game["season_start"]) & (games["minutes"] > 0)]
        joined = frozenset(of_season["player_id"]) - own
        player_ids = sorted(own | joined)
        games = games[games["player_id"].isin(player_ids)]
        played = games[games["minutes"] > 0].copy()
        played["starting_position"] = played["starting_position"].fillna("")
        return GameRoster(
            game_id=game["game_id"],
            team_id=team_id,
            day=day,
            season_start=game["season_start"],
            home=home,
            player_ids=player_ids,
            played=dict(iter(played.groupby("player_id"))),
            injuries={row["person_id"]: row for row in injuries.to_dict("records")},
            report_time=None if injuries.empty else injuries["report_time"].max().to_pydatetime(),
            facts=self.facts(player_ids),
            team_days=team_days["game_date"].tolist(),
            joined=joined,
        )

    def opponent_id(self, team_id: str, game_id: str) -> str:
        with connect(self._database) as conn:
            game = self._find_game(conn, team_id, game_id)
        return game["away_team_id"] if game["home_team_id"] == team_id else game["home_team_id"]

    def box_rows(self, team_id: str, game_id: str) -> pd.DataFrame:
        """Return the box score rows of the team in a played game."""
        with connect(self._database) as conn:
            self._find_played_game(conn, team_id, game_id)
            return read_frame(conn, queries.GAME_TEAM_ROWS, (game_id, team_id), self._player_games_dtypes)

    def facts(self, player_ids: list[str]) -> PlayerFacts:
        players = self._raw_data.frame("players")
        players = players[players["personId"].isin(player_ids)]
        full_names = players["firstName"].fillna("") + " " + players["lastName"].fillna("")
        birth_dates = pd.to_datetime(players["birthDate"], errors="coerce")
        known_birth = birth_dates.notna()
        flags = [flag_position(row) for _, row in players.iterrows()]
        return PlayerFacts(
            names=dict(zip(players["personId"], full_names.str.strip(), strict=True)),
            birth_dates=dict(zip(players["personId"][known_birth], birth_dates[known_birth], strict=True)),
            flag_positions=dict(zip(players["personId"], flags, strict=True)),
            positions=position_shares(players),
        )

    def _find_played_game(self, conn: psycopg.Connection, team_id: str, game_id: str) -> pd.Series:
        season_start = self._settings.last_season
        games = read_frame(conn, queries.TEAM_GAME, (season_start, game_id, team_id, team_id), self._games_dtypes)
        if games.empty:
            raise GameNotFoundError(team_id, game_id, season_start)
        return games.iloc[0]

    def _find_game(self, conn: psycopg.Connection, team_id: str, game_id: str) -> pd.Series:
        """Return the game from the games table. A game that is not played yet is only in the schedule."""
        try:
            return self._find_played_game(conn, team_id, game_id)
        except GameNotFoundError:
            pass
        season_start = self._settings.last_season
        scheduled = read_frame(
            conn, queries.SCHEDULE_TEAM_GAME, (season_start, game_id, team_id, team_id), self._schedule_dtypes
        )
        if scheduled.empty:
            raise GameNotFoundError(team_id, game_id, season_start)
        return scheduled.iloc[0]
