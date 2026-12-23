from datetime import date

import pandas as pd

import queries
from config import DataViewSettings, GameDataSchema
from data.season import (
    PlayerGame,
    PlayerHistory,
    PlayerReport,
    PlayerSeason,
    RosterPlayer,
    SeasonGame,
    TeamName,
    TeamRoster,
    TeamSeason,
)
from db import connect, read_frame
from errors import PlayerNotFoundError, TeamNotFoundError
from preparation.raw_data_service import RawDataService
from settings import DatabaseSettings

# The position flags of the players file, in the order of the position label (G-F, F-C).
POSITIONS = (("G", "guard"), ("F", "forward"), ("C", "center"))
# A game has 240 player minutes for a team and an overtime adds 25.
OVERTIME_MINUTES = 250


class SeasonService:
    """Read the real games and results of one team in the last season of the data view."""

    def __init__(
        self,
        game_data_schema: GameDataSchema,
        data_view_settings: DataViewSettings,
        database: DatabaseSettings,
        raw_data_service: RawDataService,
    ) -> None:
        self._settings = data_view_settings
        self._games_dtypes = game_data_schema.games
        self._teams_dtypes = game_data_schema.teams
        self._schedule_dtypes = game_data_schema.schedule
        self._played_dtypes = {**game_data_schema.player_games, "game_date": "datetime64[ns]"}
        self._game_rows_dtypes = {**game_data_schema.player_games, **game_data_schema.games}
        self._report_dtypes = {**game_data_schema.injury_reports, "game_date": "datetime64[ns]"}
        self._database = database
        self._raw_data = raw_data_service

    def team_season(self, team_id: str) -> TeamSeason:
        season_start = self._settings.last_season
        with connect(self._database) as conn:
            games = read_frame(
                conn,
                queries.TEAM_SEASON_GAMES,
                (season_start, team_id, team_id),
                self._games_dtypes,
            )
            if games.empty:
                raise TeamNotFoundError(team_id, season_start)
            team_ids = list({*games["home_team_id"], *games["away_team_id"]})
            abbreviations = read_frame(conn, queries.TEAM_ABBRS, (team_ids,), self._teams_dtypes)
            tips = read_frame(conn, queries.SCHEDULE_TIPS, (games["game_id"].tolist(),), self._schedule_dtypes)
            played = read_frame(
                conn, queries.TEAM_GAME_MINUTES, (team_id, games["game_id"].tolist()), self._played_dtypes
            )
        abbr = dict(zip(abbreviations["team_id"], abbreviations["abbr"], strict=True))
        tip = dict(zip(tips["game_id"], tips["tip"], strict=True))
        minutes = dict(zip(played["game_id"], played["minutes"], strict=True))
        season_games = []
        teams = {}
        for row in games.to_dict("records"):
            home = row["home_team_id"] == team_id
            home_id = row["home_team_id"]
            away_id = row["away_team_id"]
            teams[home_id] = TeamName(row["home_team_city"], row["home_team_name"], abbr.get(home_id, ""))
            teams[away_id] = TeamName(row["away_team_city"], row["away_team_name"], abbr.get(away_id, ""))
            season_games.append(
                SeasonGame(
                    game_id=row["game_id"],
                    date=row["game_date"].date(),
                    home=home,
                    opponent_id=row["away_team_id"] if home else row["home_team_id"],
                    team_score=int(row["home_score"] if home else row["away_score"]),
                    opponent_score=int(row["away_score"] if home else row["home_score"]),
                    tip=tip.get(row["game_id"]),
                    overtime=bool(minutes.get(row["game_id"], 0) >= OVERTIME_MINUTES),
                )
            )
        return TeamSeason(season_start, team_id, season_games, teams)

    def team_roster(self, team_id: str, before: date) -> TeamRoster:
        """Return the players whose last game before the date was for the team."""
        season_start = self._settings.last_season
        with connect(self._database) as conn:
            games = read_frame(
                conn,
                queries.TEAM_SEASON_GAME_IDS,
                (season_start, team_id, team_id),
                self._games_dtypes,
            )
            if games.empty:
                raise TeamNotFoundError(team_id, season_start)
            # The players who played for the team before the date, with every game that they played in the season.
            played = read_frame(
                conn,
                queries.TEAM_ROSTER_GAMES,
                (season_start, before, team_id, season_start, before),
                self._played_dtypes,
            )
        played["starting_position"] = played["starting_position"].fillna("")
        last_team = played.groupby("player_id")["team_id"].last()
        roster_ids = last_team[last_team == team_id].index
        names = self._player_names()
        players = []
        for player_id in roster_ids:
            own = played[played["player_id"] == player_id]
            positions = own["starting_position"]
            positions = positions[positions != ""]
            with_team = own[own["team_id"] == team_id]
            players.append(
                RosterPlayer(
                    player_id=player_id,
                    name=names.get(player_id, player_id),
                    position=positions.mode().sort_values().iloc[0] if not positions.empty else None,
                    games=len(with_team),
                    starts=int((with_team["starting_position"] != "").sum()),
                    minutes=round(float(with_team["minutes"].mean()), 1),
                    points=round(float(with_team["points"].mean()), 1),
                    rebounds=round(float(with_team["rebounds_total"].mean()), 1),
                    assists=round(float(with_team["assists"].mean()), 1),
                    last_game_date=with_team["game_date"].iloc[-1].date(),
                )
            )
        players.sort(key=lambda player: (-player.minutes, player.name))
        return TeamRoster(season_start, team_id, before, players)

    def player_history(self, team_id: str, player_id: str, before: date, season: int | None = None) -> PlayerHistory:
        """Return what is known about a player before the day.

        The games and the injury reports are of one season: the last season of the data view, or an earlier season
        that the page picks. They come with any team (a traded player keeps his games with the other team). The earlier
        seasons are regular season totals per season and team, before the last season.
        """
        last_season = self._settings.last_season
        season_start = last_season if season is None else min(season, last_season)
        with connect(self._database) as conn:
            team_games = read_frame(
                conn, queries.TEAM_SEASON_GAME_IDS, (last_season, team_id, team_id), self._games_dtypes
            )
            if team_games.empty:
                raise TeamNotFoundError(team_id, last_season)
            games = read_frame(
                conn, queries.PLAYER_SEASON_GAMES, (player_id, season_start, before), self._game_rows_dtypes
            )
            earlier = read_frame(conn, queries.PLAYER_EARLIER_GAMES, (player_id, last_season), self._game_rows_dtypes)
            reports = read_frame(conn, queries.PLAYER_REPORTS, (player_id, season_start, before), self._report_dtypes)
        facts = self._player_facts().get(player_id)
        if facts is None and games.empty and earlier.empty:
            raise PlayerNotFoundError(player_id)
        name, position, birth = facts or (player_id, None, None)
        return PlayerHistory(
            player_id=player_id,
            name=name,
            position=position,
            birth=birth,
            age=int((before - birth).days // 365.25) if birth else None,
            before=before,
            season_start=season_start,
            games=[season_game(row) for row in games.to_dict("records")],
            seasons=earlier_seasons(earlier),
            reports=[
                PlayerReport(row["game_id"], row["game_date"].date(), row["status"], row["reason"])
                for row in reports.to_dict("records")
            ],
        )

    def _player_facts(self) -> dict[str, tuple[str, str | None, date | None]]:
        """Return the name, the positions (G, F, C joined by a dash, like G-F) and the birth date of each player."""
        players = self._raw_data.frame("players")
        names = (players["firstName"].fillna("") + " " + players["lastName"].fillna("")).str.strip()
        facts = {}
        for row, name in zip(players.to_dict("records"), names, strict=True):
            flags = [letter for letter, column in POSITIONS if row.get(column) == 1]
            birth = pd.to_datetime(row["birthDate"], errors="coerce")
            facts[row["personId"]] = (name, "-".join(flags) or None, None if pd.isna(birth) else birth.date())
        return facts

    def _player_names(self) -> dict[str, str]:
        players = self._raw_data.frame("players")
        full_names = players["firstName"].fillna("") + " " + players["lastName"].fillna("")
        return dict(zip(players["personId"], full_names.str.strip(), strict=True))


def whole(value: float) -> int:
    """Return the value as an int, 0 when it is missing."""
    return 0 if pd.isna(value) else int(value)


def season_game(row: dict) -> PlayerGame:
    """Return one box score row seen from the team of the player.

    A missing minutes value is a game he did not play. 0 minutes is a game that he entered for a few seconds.
    """
    home = row["home_team_id"] == row["team_id"]
    known = row["team_id"] in (row["home_team_id"], row["away_team_id"])
    minutes = 0.0 if pd.isna(row["minutes"]) else float(row["minutes"])
    has_score = known and not pd.isna(row["home_score"]) and not pd.isna(row["away_score"])
    return PlayerGame(
        game_id=row["game_id"],
        date=row["game_date"].date(),
        team_id=row["team_id"],
        opponent_id=(row["away_team_id"] if home else row["home_team_id"]) if known else None,
        home=home if known else None,
        team_score=whole(row["home_score"] if home else row["away_score"]) if has_score else None,
        opponent_score=whole(row["away_score"] if home else row["home_score"]) if has_score else None,
        start=not pd.isna(row["starting_position"]) and row["starting_position"] != "",
        played=not pd.isna(row["minutes"]),
        minutes=round(minutes, 1),
        points=whole(row["points"]),
        rebounds=whole(row["rebounds_total"]),
        assists=whole(row["assists"]),
    )


def earlier_seasons(games: pd.DataFrame) -> list[PlayerSeason]:
    """Return the per game averages of each season and team, in the order he played them."""
    if games.empty:
        return []
    totals = (
        games.fillna({"team_id": ""})
        .groupby(["season_start", "team_id"], sort=False)
        .agg(
            first=("game_date", "min"),
            games=("game_date", "size"),
            minutes=("minutes", "sum"),
            points=("points", "sum"),
            rebounds=("rebounds_total", "sum"),
            assists=("assists", "sum"),
            fgm=("field_goals_made", "sum"),
            fga=("field_goals_attempted", "sum"),
            tpm=("three_pointers_made", "sum"),
            tpa=("three_pointers_attempted", "sum"),
            plus_minus=("plus_minus", "sum"),
        )
        .reset_index()
        .sort_values(["season_start", "first"])
    )
    return [
        PlayerSeason(
            season_start=int(row["season_start"]),
            team_id=row["team_id"],
            games=int(row["games"]),
            minutes=round(row["minutes"] / row["games"], 1),
            points=round(row["points"] / row["games"], 1),
            rebounds=round(row["rebounds"] / row["games"], 1),
            assists=round(row["assists"] / row["games"], 1),
            fg_pct=round(row["fgm"] / row["fga"], 3) if row["fga"] else None,
            three_pct=round(row["tpm"] / row["tpa"], 3) if row["tpa"] else None,
            plus_minus=round(row["plus_minus"] / row["games"], 1),
        )
        for row in totals.to_dict("records")
    ]
