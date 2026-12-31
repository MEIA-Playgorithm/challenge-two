from dataclasses import dataclass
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

# The number of pushes that the win chance explains one by one. The others go in the intercept.
TOP_DRIVERS = 5


@dataclass(frozen=True)
class DriverGroup:
    """Features that measure nearly the same thing, shown as 1 push with the value of the first one.

    Linear regression can give opposite signs to 2 features that move together, such as the Elo rating and the margin of
    last season. Alone, each push would mislead the coach. Their sum does not.
    """

    name: str
    features: tuple[str, ...]


DRIVER_GROUPS = (
    DriverGroup(
        "Strength this season and last",
        ("diff_impact", "diff_elo", "diff_previous_margin", "diff_previous_win"),
    ),
    DriverGroup(
        "Margin per game this season",
        ("diff_season_margin", "diff_opponent_adjusted_margin", "diff_last5_margin", "diff_last10_margin"),
    ),
    DriverGroup("Players who can play", ("diff_lineup_value",)),
    DriverGroup("The home team played the day before", ("home_back_to_back",)),
    DriverGroup("The away team played the day before", ("away_back_to_back",)),
    # The older versions of the model have more inputs.
    DriverGroup("Usual rotations and missing players", ("diff_plan", "diff_missing")),
    DriverGroup("Rest days of the home team", ("home_rest_days",)),
    DriverGroup("Rest days of the away team", ("away_rest_days",)),
    DriverGroup("Games played this season", ("home_games_played", "away_games_played")),
)


def margin_win_chance(model: ModelVersion, margin: float) -> float:
    """Return the chance that a team with this predicted margin wins, from the validation errors of the model."""
    sigma = model.residual_std[model.targets[0]]
    return 1 - NormalDist(margin, sigma).cdf(0)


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
            win_probability=margin_win_chance(model, margin),
            margin=round(margin, 2),
            sigma=round(model.residual_std[model.targets[0]], 2),
            algorithm=model.algorithm,
            model_version=model.version,
            cutoff=game["game_date"].iloc[0].date() - timedelta(days=1),
            drivers=drivers,
            intercept=round(margin - sum(driver.points for driver in drivers), 2),
        )

    def _drivers(self, model: ModelVersion, row: list[float], side: int) -> list[Driver]:
        """Return the push of each group: the coefficients times the distances from the train means.

        A feature outside the groups is its own group, with the name of its column. A missing value pushes nothing.
        """
        pushes = {
            feature: (value, side * weight * (value - mean))
            for feature, value, weight, mean in zip(
                model.features, row, model.model["coefficients"][0], model.model["feature_means"], strict=True
            )
            if not pd.isna(value)
        }
        grouped = {feature for group in DRIVER_GROUPS for feature in group.features}
        others = tuple(DriverGroup(feature, (feature,)) for feature in pushes if feature not in grouped)
        drivers = []
        for group in (*DRIVER_GROUPS, *others):
            known = [feature for feature in group.features if feature in pushes]
            if not known:
                continue
            value = pushes[known[0]][0]
            # A difference is home minus away in the table. The label shows it as the team minus the opponent.
            label = (
                f"{group.name}, you minus them: {side * value:+.1f}"
                if known[0].startswith("diff_")
                else f"{group.name}: {value:g}"
            )
            points = sum(pushes[feature][1] for feature in known)
            drivers.append(Driver(feature=known[0], label=label, points=round(points, 2)))
        return drivers
