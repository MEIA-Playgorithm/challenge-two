from datetime import timedelta

import queries
from ai.ml_client import MlClient, feature_rows
from ai.prediction.prediction import WinChance
from config import DataViewSettings, GameDataSchema
from db import connect, read_frame
from errors import GameNotFoundError
from settings import DatabaseSettings


class WinChanceService:
    """Give the chance that a team wins a game of the last season, from the game result model of the ML service.

    The features of a game use only games on earlier days, so the chance is valid on the day of the game.
    """

    def __init__(
        self,
        game_data_schema: GameDataSchema,
        data_view_settings: DataViewSettings,
        database: DatabaseSettings,
        ml_client: MlClient,
    ) -> None:
        self._settings = data_view_settings
        self._database = database
        self._dtypes = game_data_schema.features
        self._ml = ml_client

    def win_chance(self, team_id: str, game_id: str) -> WinChance:
        return self.win_chance_with(self._ml.get_model("game_result"), team_id, game_id)

    def win_chance_with(self, model: dict, team_id: str, game_id: str) -> WinChance:
        """Give the win chance from the summary of the game result model that the caller has read."""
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
        home_probability = self._ml.predict("game_result", feature_rows(game, model["features"]))[0][0]
        return WinChance(
            game_id=game_id,
            home=home,
            win_probability=home_probability if home else 1 - home_probability,
            technique=model["technique"],
            cutoff=game["game_date"].iloc[0].date() - timedelta(days=1),
            drivers=[],
        )
