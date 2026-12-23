from datetime import timedelta
from statistics import NormalDist

import pandas as pd

import queries
from ai.ml_client import MlClient
from ai.prediction.prediction import Driver, WinChance
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion
from config import DataViewSettings, GameDataSchema
from db import connect, read_frame
from errors import GameNotFoundError
from settings import DatabaseSettings

# The number of features that the win chance explains one by one. The others go in the intercept.
TOP_DRIVERS = 5
# The names of the features of the game result model, for the drivers. A feature without a name shows its column.
FEATURE_NAMES = {
    "diff_season_margin": "Margin per game this season",
    "diff_last5_margin": "Margin per game in the last 5",
    "diff_last10_margin": "Margin per game in the last 10",
    "diff_previous_win": "Win share last season",
    "diff_previous_margin": "Margin per game last season",
    "diff_opponent_adjusted_margin": "Margin adjusted for the opponents",
    "home_games_played": "Games played by the home team",
    "away_games_played": "Games played by the away team",
    "home_rest_days": "Rest days of the home team",
    "away_rest_days": "Rest days of the away team",
    "home_back_to_back": "Home team on a back-to-back",
    "away_back_to_back": "Away team on a back-to-back",
    "diff_plan": "Expected production of the players",
}


def home_win_chance(model: ModelVersion, home_margin: float) -> float:
    """Return the chance that the home team wins, from the predicted home margin and the validation errors."""
    sigma = model.residual_std[model.targets[0]]
    return 1 - NormalDist(home_margin, sigma).cdf(0)


class WinChanceService:
    """Give the chance that a team wins a game of the last season, from the active game result model.

    The model predicts the home margin. The features of a game use only games on earlier days, so the chance is valid
    on the day of the game.
    """

    def __init__(
        self,
        game_data_schema: GameDataSchema,
        data_view_settings: DataViewSettings,
        database: DatabaseSettings,
        ml_client: MlClient,
        model_repository: ModelRepository,
    ) -> None:
        self._settings = data_view_settings
        self._database = database
        self._dtypes = game_data_schema.features
        self._ml = ml_client
        self._models = model_repository

    def win_chance(self, team_id: str, game_id: str) -> WinChance:
        return self.win_chance_with(self._models.active_model("game_result"), team_id, game_id)

    def win_chance_with(self, model: ModelVersion, team_id: str, game_id: str) -> WinChance:
        """Give the win chance from the game result model that the caller has read."""
        season_start = self._settings.last_season
        with connect(self._database) as conn:
            game = read_frame(
                conn,
                queries.TEAM_GAME_FEATURES,
                (season_start, game_id, team_id, team_id),
                self._dtypes,
            )
        if game.empty:
            raise GameNotFoundError(team_id, game_id, season_start)
        home = game["home_team_id"].iloc[0] == team_id
        row = game[model.features].iloc[0].tolist()
        home_margin = self._ml.predict(model.model, [row])[0][0]
        # The drivers and the margin are from the side of the team.
        side = 1 if home else -1
        drivers = sorted(self._drivers(model, row, side), key=lambda driver: abs(driver.points), reverse=True)[
            :TOP_DRIVERS
        ]
        margin = side * home_margin
        return WinChance(
            game_id=game_id,
            home=home,
            win_probability=home_win_chance(model, home_margin) if home else 1 - home_win_chance(model, home_margin),
            margin=round(margin, 2),
            sigma=round(model.residual_std[model.targets[0]], 2),
            algorithm=model.algorithm,
            model_version=model.version,
            cutoff=game["game_date"].iloc[0].date() - timedelta(days=1),
            drivers=drivers,
            intercept=round(margin - sum(driver.points for driver in drivers), 2),
        )

    def _drivers(self, model: ModelVersion, row: list[float], side: int) -> list[Driver]:
        """Return the push of each feature with a value: the coefficient times the distance from the train mean."""
        drivers = []
        for feature, value, weight, mean in zip(
            model.features, row, model.model["coefficients"][0], model.model["feature_means"], strict=True
        ):
            if pd.isna(value):
                continue
            points = side * weight * (value - mean)
            name = FEATURE_NAMES.get(feature, feature)
            # A difference is home minus away in the table. The label shows it as the team minus the opponent.
            label = (
                f"{name}, you minus them: {side * value:+.1f}" if feature.startswith("diff_") else f"{name}: {value:g}"
            )
            drivers.append(Driver(feature=feature, label=label, points=round(points, 2)))
        return drivers
