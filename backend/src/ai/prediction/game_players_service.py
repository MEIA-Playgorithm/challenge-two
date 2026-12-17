from collections import deque
from dataclasses import dataclass
from datetime import timedelta

import pandas as pd
import psycopg

import queries
from ai.ml_client import MlClient, feature_rows
from ai.prediction.prediction import (
    BoxScoreLine,
    GameBoxScore,
    GamePlayer,
    GamePlayers,
    PlayerPrediction,
    PlayerRanges,
    Range,
    StatLine,
)
from config import DataViewSettings, GameDataSchema
from db import connect, read_frame
from errors import GameNotFoundError
from features.availability_features import (
    AVAILABILITY_FEATURE_COLUMNS,
    PlayerAvailabilityHistory,
    availability_feature_row,
)
from features.player_features import player_feature_row
from preparation.raw_data_service import RawDataService
from settings import DatabaseSettings

POSITIONS = ["G", "F", "C"]
RECENT_GAMES = 10
FORM_GAMES = 3
FATIGUE_GAMES = 3
FATIGUE_DAYS = 7
# A player is listed for a game when his last game before it was for the team and one of its last games.
ROSTER_TEAM_GAMES = 10
PLAYED_COLUMNS = [
    "player_id",
    "game_date",
    "season_start",
    "starting_position",
    "minutes",
    "points",
    "rebounds_total",
    "assists",
]

LISTED_COLUMNS = ["player_id", "game_date", "season_start", "minutes"]


@dataclass(frozen=True)
class PlayerTables:
    """The played games and the listed games of each player of a roster before a day, oldest first, and the facts of each player from the raw players table."""

    played: dict[str, pd.DataFrame]
    listed: dict[str, pd.DataFrame]
    names: dict[str, str]
    birth_dates: dict[str, pd.Timestamp]
    flag_positions: dict[str, str]


def round_or_none(value: float, digits: int = 1) -> float | None:
    return None if pd.isna(value) else round(float(value), digits)


def production(games: pd.DataFrame) -> pd.Series:
    return games["points"] + 1.2 * games["rebounds_total"] + 1.5 * games["assists"]


def weighted_production(prediction: PlayerPrediction, weights: dict[str, float]) -> float:
    """Return the predicted points, rebounds and assists of a player, each times its weight."""
    return (
        weights["points"] * prediction.points
        + weights["rebounds_total"] * prediction.rebounds
        + weights["assists"] * prediction.assists
    )


def value_per_minute(
    prediction: PlayerPrediction | None, availability: float, minutes: float | None, weights: dict[str, float]
) -> float | None:
    """Return the weighted production per minute of a player, times his chance to play.

    The plan and the players route both use it. It is None for a player with no prediction or no minutes.
    """
    if prediction is None or not minutes:
        return None
    return weighted_production(prediction, weights) * availability / minutes


def eighty_percent_range(value: float, validation_mae: float) -> Range:
    """Return the 80% range of a prediction.

    The 80% range of a normal error is 1.28 standard deviations on each side. The standard deviation of a normal
    error is about 1.25 times its mean absolute error. The range is not below 0 because a stat is never negative.
    """
    half_width = 1.28 * 1.25 * validation_mae
    return Range(value=value, low=max(0.0, value - half_width), high=value + half_width)


def first_last_name(name: str) -> str:
    """Return "First Last" from the "Last, First" name of an injury report. A name with no comma stays as it is."""
    last, comma, first = name.partition(",")
    return f"{first.strip()} {last.strip()}" if comma else name.strip()


def flag_position(row: pd.Series) -> str:
    if row["center"] == 1:
        return "C"
    if row["forward"] == 1:
        return "F"
    if row["guard"] == 1:
        return "G"
    return "F"


class GamePlayersService:
    """Describe the players of one game of the last season: their form before the game and a prediction.

    The list of players uses only what is known before the game: the players whose last game before the game was for
    the team and one of its last 10 games, and the players of the injury report of the team. The game needs no box score, so
    a game of the schedule that is not played yet works. Every value uses only games on earlier days. The earlier
    games of the players are read from the database at each call.
    """

    def __init__(
        self,
        game_data_schema: GameDataSchema,
        data_view_settings: DataViewSettings,
        database: DatabaseSettings,
        raw_data_service: RawDataService,
        ml_client: MlClient,
        weights: dict[str, float],
    ) -> None:
        self._schema = game_data_schema
        self._settings = data_view_settings
        self._database = database
        self._raw_data = raw_data_service
        self._ml = ml_client
        self._weights = weights
        self._games_dtypes = game_data_schema.games
        self._schedule_dtypes = game_data_schema.schedule
        self._injury_dtypes = game_data_schema.injury_reports
        self._player_games_dtypes = {
            **game_data_schema.player_games,
            "game_date": "datetime64[ns]",
            "season_start": "int64",
        }

    def players(self, team_id: str, game_id: str) -> GamePlayers:
        player_model = self._ml.get_model("player_performance")
        availability_model = self._ml.get_model("availability")
        minutes_model = self._ml.get_model("player_minutes")
        return self.players_with(player_model, availability_model, minutes_model, team_id, game_id)

    def players_with(
        self, model: dict, availability_model: dict, minutes_model: dict, team_id: str, game_id: str
    ) -> GamePlayers:
        """Describe the players with the model summaries that the caller has read.

        The summaries are of the player performance, the availability and the minutes models.
        """
        with connect(self._database) as conn:
            game = self._find_game(conn, team_id, game_id)
            day = game["game_date"]
            injuries = read_frame(conn, queries.GAME_TEAM_INJURIES, (game_id, team_id), self._injury_dtypes)
            player_ids = self._roster_ids(conn, team_id, day, injuries)
            tables = self._player_tables(conn, player_ids, day)
            back_to_back = self._played_the_day_before(conn, team_id, day)
        home = int(game["home_team_id"] == team_id)
        injury_rows = {row["person_id"]: row for row in injuries.to_dict("records")}
        report_time = None if injuries.empty else injuries["report_time"].max().to_pydatetime()
        errors = StatLine(
            points=model["validation"]["mae_points"],
            rebounds=model["validation"]["mae_rebounds_total"],
            assists=model["validation"]["mae_assists"],
        )

        earlier_games = {}
        player_rows = {}
        for player_id in player_ids:
            earlier = tables.played.get(player_id)
            earlier_games[player_id] = earlier
            if earlier is None:
                continue
            season = earlier[earlier["season_start"] == game["season_start"]].tail(max(self._schema.player_windows))
            if len(season) >= self._schema.player_min_games:
                history = deque(
                    zip(season["game_date"], season[self._schema.player_history].to_numpy().tolist(), strict=True),
                )
                player_rows[player_id] = player_feature_row(history, day, home, self._schema)
        model_predictions = {}
        minutes_predictions = {}
        if player_rows:
            features = pd.DataFrame.from_dict(player_rows, orient="index")
            predicted = pd.DataFrame(
                self._ml.predict("player_performance", feature_rows(features, model["features"])),
                index=features.index,
                columns=model["target"],
            )
            model_predictions = predicted.to_dict("index")
            minutes = self._ml.predict("player_minutes", feature_rows(features, minutes_model["features"]))
            minutes_mae = minutes_model["validation"]["mae_minutes"]
            minutes_predictions = {
                player_id: eighty_percent_range(round(values[0], 1), minutes_mae)
                for player_id, values in zip(features.index, minutes, strict=True)
            }

        availability = self._availability_chances(availability_model, game, player_ids, tables, back_to_back, home)

        players = []
        for player_id in player_ids:
            earlier = earlier_games[player_id]
            recent = earlier.tail(RECENT_GAMES) if earlier is not None else None
            prediction = None
            if player_id in model_predictions:
                values = model_predictions[player_id]
                prediction = PlayerPrediction(
                    points=round(values["points"], 1),
                    rebounds=round(values["rebounds_total"], 1),
                    assists=round(values["assists"], 1),
                    source="model",
                )
            elif recent is not None and not recent.empty:
                prediction = PlayerPrediction(
                    points=round_or_none(recent["points"].mean()) or 0.0,
                    rebounds=round_or_none(recent["rebounds_total"].mean()) or 0.0,
                    assists=round_or_none(recent["assists"].mean()) or 0.0,
                    source="average",
                )
            players.append(
                self._game_player(
                    player_id,
                    tables,
                    earlier,
                    recent,
                    prediction,
                    errors,
                    availability[player_id],
                    day,
                    injury_rows.get(player_id),
                    minutes_predictions.get(player_id),
                ),
            )
        players.sort(key=lambda player: (player.minutes is None, -(player.minutes or 0.0), player.name))
        return GamePlayers(game_id, team_id, day.date(), model["technique"], report_time, players)

    def box_score(self, team_id: str, game_id: str) -> GameBoxScore:
        with connect(self._database) as conn:
            self._find_played_game(conn, team_id, game_id)
            roster = read_frame(
                conn,
                queries.GAME_TEAM_ROWS,
                (game_id, team_id),
                self._player_games_dtypes,
            )
        names, _, _ = self._player_facts(roster["player_id"].tolist())
        lines = []
        for row in roster.to_dict("records"):
            played = row["minutes"] > 0
            lines.append(
                BoxScoreLine(
                    player_id=row["player_id"],
                    name=names.get(row["player_id"], row["player_id"]),
                    played=played,
                    minutes=round_or_none(row["minutes"] if played else 0.0) or 0.0,
                    points=(0.0 if pd.isna(row["points"]) or not played else float(row["points"])),
                    rebounds=(0.0 if pd.isna(row["rebounds_total"]) or not played else float(row["rebounds_total"])),
                    assists=(0.0 if pd.isna(row["assists"]) or not played else float(row["assists"])),
                ),
            )
        lines.sort(key=lambda line: (-line.minutes, line.name))
        return GameBoxScore(game_id, team_id, lines)

    def _availability_chances(
        self,
        model: dict,
        game: pd.Series,
        player_ids: list[str],
        tables: PlayerTables,
        back_to_back: int,
        home: int,
    ) -> dict[str, float]:
        """Return the chance that each listed player plays the game, from his listed games on earlier days."""
        day = game["game_date"]
        season = int(game["season_start"])
        if not player_ids:
            return {}
        rows = {}
        for player_id in player_ids:
            history = PlayerAvailabilityHistory()
            listed = tables.listed.get(player_id)
            if listed is not None:
                for earlier in listed.to_dict("records"):
                    history.add(
                        earlier["game_date"],
                        int(earlier["season_start"]),
                        earlier["minutes"],
                        played=earlier["minutes"] > 0,
                    )
            rows[player_id] = availability_feature_row(history, day, season, back_to_back, home)
        features = pd.DataFrame.from_dict(rows, orient="index", columns=AVAILABILITY_FEATURE_COLUMNS)
        predictions = self._ml.predict("availability", feature_rows(features, model["features"]))
        return {
            player_id: round(prediction[0], 2)
            for player_id, prediction in zip(features.index, predictions, strict=True)
        }

    def _find_played_game(self, conn: psycopg.Connection, team_id: str, game_id: str) -> pd.Series:
        season_start = self._settings.last_season
        games = read_frame(
            conn,
            queries.TEAM_GAME,
            (season_start, game_id, team_id, team_id),
            self._games_dtypes,
        )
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
            conn,
            queries.SCHEDULE_TEAM_GAME,
            (season_start, game_id, team_id, team_id),
            self._schedule_dtypes,
        )
        if scheduled.empty:
            raise GameNotFoundError(team_id, game_id, season_start)
        return scheduled.iloc[0]

    def _roster_ids(
        self, conn: psycopg.Connection, team_id: str, day: pd.Timestamp, injuries: pd.DataFrame
    ) -> list[str]:
        """Return the players that the team lists for a game, from what is known before the day.

        A player is listed when his last game before the day was for the team and one of its last 10 games
        before the day (across seasons), or when he is on
        the injury report of the team. A player who is out stays in the list with his status.
        """
        recent = read_frame(
            conn,
            queries.TEAM_RECENT_PLAYER_IDS,
            (team_id, team_id, day, ROSTER_TEAM_GAMES, day, team_id),
            self._player_games_dtypes,
        )
        return sorted({*recent["player_id"], *injuries["person_id"]})

    def _played_the_day_before(self, conn: psycopg.Connection, team_id: str, day: pd.Timestamp) -> int:
        """Return 1 when the team has a game on the day before."""
        yesterday = day - pd.Timedelta(days=1)
        games = read_frame(
            conn,
            queries.TEAM_GAMES_ON_DAY,
            (yesterday, team_id, team_id, yesterday, team_id, team_id),
            self._games_dtypes,
        )
        return int(not games.empty)

    def _game_player(
        self,
        player_id: str,
        tables: PlayerTables,
        earlier: pd.DataFrame | None,
        recent: pd.DataFrame | None,
        prediction: PlayerPrediction | None,
        errors: StatLine,
        availability: float,
        day: pd.Timestamp,
        injury: dict | None,
        minutes_prediction: Range | None,
    ) -> GamePlayer:
        birth_date = tables.birth_dates.get(player_id)
        # A player who is not in the raw players table keeps the name of the injury report.
        report_name = first_last_name(injury["player_name"]) if injury and pd.notna(injury["player_name"]) else None
        form = 0.0
        days_since_last_game = None
        fatigue = 0.0
        minutes = points = rebounds = assists = None
        if earlier is not None and recent is not None and not earlier.empty:
            minutes = round_or_none(recent["minutes"].mean())
            points = round_or_none(recent["points"].mean())
            rebounds = round_or_none(recent["rebounds_total"].mean())
            assists = round_or_none(recent["assists"].mean())
            days_since_last_game = (day - earlier["game_date"].iloc[-1]).days
            near = earlier[earlier["game_date"] >= day - pd.Timedelta(days=FATIGUE_DAYS)]
            fatigue = float(near.tail(FATIGUE_GAMES)["minutes"].sum())
            base = production(recent).mean()
            short = production(recent.tail(FORM_GAMES)).mean()
            if pd.notna(base) and pd.notna(short):
                form = round(float(short - base), 2)
        ranges = None
        if prediction is not None:
            ranges = PlayerRanges(
                points=eighty_percent_range(prediction.points, errors.points),
                rebounds=eighty_percent_range(prediction.rebounds, errors.rebounds),
                assists=eighty_percent_range(prediction.assists, errors.assists),
            )
        return GamePlayer(
            player_id=player_id,
            name=tables.names.get(player_id) or report_name or player_id,
            position=self._position(player_id, tables, earlier),
            age=round_or_none((day - birth_date).days / 365.25) if birth_date is not None else None,
            minutes=minutes,
            points=points,
            rebounds=rebounds,
            assists=assists,
            fatigue=round(fatigue, 1),
            days_since_last_game=days_since_last_game,
            form=form,
            # The status and the reason come from the last injury report before the day of the game.
            status=injury["status"] if injury else None,
            status_reason=injury["reason"] if injury and pd.notna(injury["reason"]) else None,
            cutoff=day.date() - timedelta(days=1),
            availability=availability,
            prediction=prediction,
            spread=(
                StatLine(round(errors.points, 1), round(errors.rebounds, 1), round(errors.assists, 1))
                if prediction is not None and prediction.source == "model"
                else None
            ),
            # The minutes model predicts the minutes of a player with enough games this season. No player roles yet.
            minutes_prediction=minutes_prediction,
            ranges=ranges,
            value_per_minute=value_per_minute(prediction, availability, minutes, self._weights),
            role=None,
        )

    def _position(self, player_id: str, tables: PlayerTables, earlier: pd.DataFrame | None) -> str:
        if earlier is not None:
            starts = earlier["starting_position"]
            starts = starts[starts.isin(POSITIONS)]
            if not starts.empty:
                return starts.mode().sort_values().iloc[0]
        return tables.flag_positions.get(player_id, "F")

    def _player_tables(self, conn: psycopg.Connection, player_ids: list[str], day: pd.Timestamp) -> PlayerTables:
        """Read the games of the players on days before the day, oldest first."""
        listed = read_frame(
            conn,
            queries.PLAYERS_EARLIER_GAMES,
            (player_ids, day),
            self._player_games_dtypes,
        )
        played = listed[listed["minutes"] > 0].copy()
        played["starting_position"] = played["starting_position"].fillna("")
        history_columns = [stat for stat in self._schema.player_history if stat not in PLAYED_COLUMNS]
        played = played[PLAYED_COLUMNS + history_columns]
        names, birth_dates, flag_positions = self._player_facts(player_ids)
        return PlayerTables(
            played=dict(iter(played.groupby("player_id"))),
            listed=dict(iter(listed[LISTED_COLUMNS].groupby("player_id"))),
            names=names,
            birth_dates=birth_dates,
            flag_positions=flag_positions,
        )

    def _player_facts(self, player_ids: list[str]) -> tuple[dict[str, str], dict[str, pd.Timestamp], dict[str, str]]:
        """Return the name, the birth date and the position flag of each player, from the raw players table."""
        players = self._raw_data.frame("players")
        players = players[players["personId"].isin(player_ids)]
        full_names = players["firstName"].fillna("") + " " + players["lastName"].fillna("")
        birth_dates = pd.to_datetime(players["birthDate"], errors="coerce")
        known_birth = birth_dates.notna()
        flags = [flag_position(row) for _, row in players.iterrows()]
        return (
            dict(zip(players["personId"], full_names.str.strip(), strict=True)),
            dict(zip(players["personId"][known_birth], birth_dates[known_birth], strict=True)),
            dict(zip(players["personId"], flags, strict=True)),
        )
