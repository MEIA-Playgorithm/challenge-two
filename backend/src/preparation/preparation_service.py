from dataclasses import dataclass

from config import GameDataSchema
from db import connect, write_table
from features.availability_features import build_availability_features
from features.game_features import build_features
from features.player_features import build_player_features
from preparation.clean_data import prepare_games, prepare_player_games, prepare_team_games
from preparation.raw_data_repository import RawDataRepository
from settings import DatabaseSettings


@dataclass(frozen=True)
class TableCount:
    name: str
    rows: int


@dataclass(frozen=True)
class PreparationResult:
    tables: list[TableCount]


class PreparationService:
    """Clean the raw CSV files, build the features and write the 6 tables to the database.

    The tables are emptied and filled again at each run. The run is one transaction.
    """

    def __init__(
        self, game_data_schema: GameDataSchema, raw_data_repository: RawDataRepository, database: DatabaseSettings
    ) -> None:
        self._schema = game_data_schema
        self._repository = raw_data_repository
        self._database = database

    def prepare(self) -> PreparationResult:
        schema = self._schema
        games = prepare_games(self._repository.read(schema.games_file, schema.raw_games), schema)
        team_games = prepare_team_games(
            self._repository.read(schema.team_statistics_file, schema.raw_team_statistics), schema
        )
        player_games = prepare_player_games(
            self._repository.read(schema.player_statistics_file, schema.raw_player_statistics), schema
        )
        # The feature tables cover the seasons from the first season of the config.
        feature_games = games[games["season_start"] >= schema.first_season]
        tables = {
            "games": games,
            "team_games": team_games,
            "player_games": player_games,
            "game_features": build_features(feature_games, team_games, schema),
            "player_features": build_player_features(player_games, feature_games, schema),
            "availability_features": build_availability_features(player_games, feature_games),
        }
        with connect(self._database) as conn:
            for name, frame in tables.items():
                write_table(conn, name, frame)
        return PreparationResult([TableCount(name, len(frame)) for name, frame in tables.items()])
