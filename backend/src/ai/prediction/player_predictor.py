"""Predict the points, rebounds, assists and minutes of the players of a game."""

from collections import deque
from dataclasses import dataclass

import pandas as pd

from ai.ml_client import MlClient
from ai.prediction.player_reader import GameRoster
from ai.prediction.prediction import PlayerPrediction, Range
from ai.prediction.production import eighty_percent_range
from ai.training.training import ModelVersion
from config import GameDataSchema
from features.player_features import player_feature_row
from features.usual_rotation import RECENT_GAMES


@dataclass(frozen=True)
class Forecast:
    """minutes is the predicted minutes with their range. It is None for a prediction from averages."""

    prediction: PlayerPrediction
    minutes: Range | None


def average_forecast(games: pd.DataFrame) -> Forecast:
    """Return the averages of the last games of a player."""
    recent = games.tail(RECENT_GAMES)
    return Forecast(
        PlayerPrediction(
            points=round(float(recent["points"].mean()), 1),
            rebounds=round(float(recent["rebounds_total"].mean()), 1),
            assists=round(float(recent["assists"].mean()), 1),
            source="average",
        ),
        None,
    )


class PlayerPredictor:
    """Use the player performance model for a player with enough games this season, and averages for the others."""

    def __init__(self, game_data_schema: GameDataSchema, ml_client: MlClient) -> None:
        self._schema = game_data_schema
        self._ml = ml_client

    def predict(self, model: ModelVersion, roster: GameRoster) -> dict[str, Forecast]:
        """Return the forecast of each player with an earlier game."""
        forecasts = {player_id: average_forecast(games) for player_id, games in roster.played.items()}
        rows = {}
        for player_id, games in roster.played.items():
            season = games[games["season_start"] == roster.season_start].tail(max(self._schema.player_windows))
            if len(season) >= self._schema.player_min_games:
                history = deque(
                    zip(season["game_date"], season[self._schema.player_history].to_numpy().tolist(), strict=True)
                )
                rows[player_id] = player_feature_row(history, roster.day, int(roster.home), self._schema)
        if not rows:
            return forecasts
        features = pd.DataFrame.from_dict(rows, orient="index")
        predicted = self._ml.predict(model.model, features[model.features].to_numpy().tolist())
        for player_id, values in zip(features.index, predicted, strict=True):
            stats = dict(zip(model.targets, values, strict=True))
            prediction = PlayerPrediction(
                points=round(stats["points"], 1),
                rebounds=round(stats["rebounds_total"], 1),
                assists=round(stats["assists"], 1),
                source="model",
            )
            minutes = eighty_percent_range(round(stats["minutes"], 1), model.validation["mae_minutes"])
            forecasts[player_id] = Forecast(prediction, minutes)
        return forecasts
