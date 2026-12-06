from threading import Lock

import pandas as pd

from config import GameDataSchema
from errors import UnknownTableError
from preparation.raw_data_repository import RawDataRepository


class RawDataService:
    """Read the raw tables. Each table is read once, on first use, and kept in memory.

    FastAPI runs sync handlers in a thread pool, so a lock stops two requests from reading the same big file at once.
    """

    def __init__(self, game_data_schema: GameDataSchema, raw_data_repository: RawDataRepository) -> None:
        self._repository = raw_data_repository
        # The name of each raw table, with its file and its columns.
        self._tables = {
            "games": (game_data_schema.games_file, game_data_schema.raw_games),
            "team_statistics": (game_data_schema.team_statistics_file, game_data_schema.raw_team_statistics),
            "player_statistics": (game_data_schema.player_statistics_file, game_data_schema.raw_player_statistics),
            "players": (game_data_schema.players_file, game_data_schema.raw_players),
        }
        self._frames: dict[str, pd.DataFrame] = {}
        self._lock = Lock()

    def frame(self, name: str) -> pd.DataFrame:
        """Return the raw table. Callers must not change it."""
        if name not in self._tables:
            raise UnknownTableError(name)
        with self._lock:
            if name not in self._frames:
                file, columns = self._tables[name]
                self._frames[name] = self._repository.read(file, columns)
            return self._frames[name]
