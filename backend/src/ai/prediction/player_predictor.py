"""Predict the points, rebounds, assists and minutes of the players of a game."""

from dataclasses import dataclass

import pandas as pd

from ai.ml_client import MlClient
from ai.prediction.player_reader import GameRoster
from ai.prediction.prediction import PlayerPrediction, Range
from ai.prediction.production import player_range
from ai.training.fitting import predict
from ai.training.training import ModelVersion
from config import GameDataSchema
from features.expected_rotation import ANY_POSITION, GameBefore, past_games
from features.player_features import (
    DecayedAverages,
    back_to_back,
    feature_row,
    read_team_mates,
    season_history,
)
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

    def rows(self, roster: GameRoster) -> pd.DataFrame:
        """Return the model columns of each player with enough games this season, by player."""
        averages = {
            player_id: DecayedAverages.of_games(games, self._schema) for player_id, games in roster.played.items()
        }
        statuses = {player_id: injury["status"] for player_id, injury in roster.injuries.items()}
        team_mates = read_team_mates(
            roster.played,
            averages,
            roster.team_id,
            roster.team_days,
            statuses,
            self._schema,
            roster.joined,
            roster.chances,
            roster.facts.positions,
        )
        game = GameBefore(
            roster.day,
            roster.team_id,
            int(roster.home),
            team_mates,
            back_to_back(roster.team_days, roster.day),
            roster.opponent_factor,
        )
        rows = {}
        for player_id, games in roster.played.items():
            history = season_history(games, roster.season_start, self._schema)
            if len(history) >= self._schema.player_min_games:
                rows[player_id] = feature_row(
                    player_id,
                    roster.facts.positions.get(player_id, ANY_POSITION),
                    history,
                    past_games(games),
                    averages[player_id],
                    game,
                    self._schema,
                )
        return pd.DataFrame.from_dict(rows, orient="index")

    def predict(self, model: ModelVersion, roster: GameRoster) -> dict[str, Forecast]:
        """Return the forecast of each player with an earlier game."""
        forecasts = {player_id: average_forecast(games) for player_id, games in roster.played.items()}
        features = self.rows(roster)
        if features.empty:
            return forecasts
        predicted = predict(self._ml, model.model, features).tolist()
        for player_id, values in zip(features.index, predicted, strict=True):
            stats = dict(zip(model.targets, values, strict=True))
            prediction = PlayerPrediction(
                points=round(stats["points"], 1),
                rebounds=round(stats["rebounds_total"], 1),
                assists=round(stats["assists"], 1),
                source="model",
            )
            minutes = player_range(model, "minutes", round(stats["minutes"], 1))
            forecasts[player_id] = Forecast(prediction, minutes)
        return forecasts
