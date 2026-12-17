from datetime import date

import queries
from config import DataViewSettings, GameDataSchema
from data.season import RosterPlayer, SeasonGame, TeamName, TeamRoster, TeamSeason
from db import connect, read_frame
from errors import TeamNotFoundError
from preparation.raw_data_service import RawDataService
from settings import DatabaseSettings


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
        abbr = dict(zip(abbreviations["team_id"], abbreviations["abbr"], strict=True))
        tip = dict(zip(tips["game_id"], tips["tip"], strict=True))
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

    def _player_names(self) -> dict[str, str]:
        players = self._raw_data.frame("players")
        full_names = players["firstName"].fillna("") + " " + players["lastName"].fillna("")
        return dict(zip(players["personId"], full_names.str.strip(), strict=True))
