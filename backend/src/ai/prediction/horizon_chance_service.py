from datetime import date

import pandas as pd
import psycopg

import queries
from ai.ml_client import MlClient
from ai.training.model_repository import ModelRepository
from ai.training.play_classifier import CHANCE_TYPES
from ai.training.training import ModelVersion
from config import DataViewSettings, GameDataSchema
from db import connect, read_frame
from errors import GameNotFoundError
from features.elo import add_elo
from features.game_features import build_fixture_features
from features.opening_squads import SQUAD_TYPES
from settings import DatabaseSettings

FIXTURE_COLUMNS = ["game_id", "game_date", "season_start", "home_team_id", "away_team_id"]


def fixture_rows(
    conn: psycopg.Connection,
    fixtures: pd.DataFrame,
    season_start: int,
    schema: GameDataSchema,
    weights: dict[str, float],
) -> pd.DataFrame:
    """Return the game features of games of one season, from what is known before the first of them."""
    # The features need the season of the games and the season before it only.
    first_season = season_start - 1
    first_day = fixtures["game_date"].min()
    history = read_frame(conn, queries.GAMES_BEFORE_DAY, (first_season, first_day), schema.games)
    player_games = read_frame(conn, queries.PLAYER_GAMES_BEFORE_DAY, (first_season, first_day), schema.player_games)
    # Only the reports known on the day of the first game: a later report would be news from the future.
    injury_reports = read_frame(
        conn, queries.INJURIES_OF_GAMES, (fixtures["game_id"].tolist(), first_day), schema.injury_reports
    )
    chances = read_frame(conn, queries.CHANCES_OF_GAMES, (fixtures["game_id"].tolist(), first_day), CHANCE_TYPES)
    squads = read_frame(conn, queries.OPENING_SQUADS, (season_start,), SQUAD_TYPES)
    schedule = read_frame(conn, queries.SEASON_SCHEDULE, (season_start,), schema.games)
    team_games = read_frame(conn, queries.TEAM_GAMES_FROM_SEASON, (first_season,), schema.team_games)
    features = build_fixture_features(
        history,
        team_games,
        fixtures[FIXTURE_COLUMNS],
        schedule,
        schema,
        player_games,
        injury_reports,
        chances,
        squads,
        weights,
    )
    # Elo carries state through all earlier seasons, unlike the rolling feature windows.
    elo_history = read_frame(conn, queries.GAMES_BEFORE_DAY, (schema.first_season, first_day), schema.games)
    elo_history = elo_history.assign(home_win=(elo_history["home_score"] > elo_history["away_score"]).astype(float))
    rated = add_elo(pd.concat([elo_history, features], ignore_index=True)).set_index("game_id")
    features["diff_elo"] = rated.loc[features["game_id"], "diff_elo"].to_numpy()
    features["elo_probability"] = rated.loc[features["game_id"], "elo_probability"].to_numpy()
    return features


class HorizonChanceService:
    """Predict the margin of a team in each of its next games, with the game result model.

    The features of the games use only the games on days before the first game. The stored game features of a later
    game hold the real results of the games before it, so they are not used here. The model is fit on the train
    seasons, so the games of the last season never train it.
    """

    def __init__(
        self,
        game_data_schema: GameDataSchema,
        data_view_settings: DataViewSettings,
        database: DatabaseSettings,
        ml_client: MlClient,
        model_repository: ModelRepository,
        weights: dict[str, float],
    ) -> None:
        self._schema = game_data_schema
        self._settings = data_view_settings
        self._database = database
        self._ml = ml_client
        self._models = model_repository
        self._weights = weights

    def horizon_margins(self, model: ModelVersion, team_id: str, game_ids: list[str]) -> tuple[float, ...]:
        """Return the predicted margin of the team in each game, from the game result model that the caller has read."""
        season_start = self._settings.last_season
        with connect(self._database) as conn:
            fixtures = read_frame(
                conn, queries.TEAM_FIXTURES, (season_start, game_ids, team_id, team_id), self._schema.games
            )
            for game_id in game_ids:
                if game_id not in set(fixtures["game_id"]):
                    raise GameNotFoundError(team_id, game_id, season_start)
            features = fixture_rows(conn, fixtures, season_start, self._schema, self._weights)
        predictions = self._ml.predict(model.model, features[model.features].to_numpy().tolist())
        home_margins = pd.Series([prediction[0] for prediction in predictions], index=features.index)
        home = fixtures.set_index("game_id")["home_team_id"] == team_id
        return tuple(float(home_margins.loc[game_id] * (1 if home.loc[game_id] else -1)) for game_id in game_ids)

    def margins_to_the_end(
        self, model: ModelVersion, team_ids: tuple[str, ...], day: date
    ) -> dict[str, tuple[float, ...]]:
        """Return the predicted margins of each team in its games from the day to the end of the season.

        1 of the teams must play on the day. Then the features of every game stop on the day before.
        """
        ids = list(team_ids)
        season_start = self._settings.last_season
        with connect(self._database) as conn:
            fixtures = read_frame(conn, queries.TEAMS_GAMES_FROM_DAY, (season_start, day, ids, ids), self._schema.games)
            features = fixture_rows(conn, fixtures, season_start, self._schema, self._weights)
        predictions = self._ml.predict(model.model, features[model.features].to_numpy().tolist())
        home_margins = dict(zip(features.index, (prediction[0] for prediction in predictions), strict=True))
        margins: dict[str, list[float]] = {team_id: [] for team_id in team_ids}
        for game in fixtures.to_dict("records"):
            for team_id, side in ((game["home_team_id"], 1), (game["away_team_id"], -1)):
                if team_id in margins:
                    margins[team_id].append(float(side * home_margins[game["game_id"]]))
        return {team_id: tuple(values) for team_id, values in margins.items()}
