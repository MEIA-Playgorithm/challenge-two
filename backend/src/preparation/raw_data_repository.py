from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from errors import InvalidDataError


@dataclass(frozen=True)
class CsvFile:
    path: str
    size_bytes: int
    column_count: int


class RawDataRepository:
    """Read raw CSV files from the data folder. Paths are relative to that folder."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir

    def read(self, relative_path: str, schema: dict[str, str]) -> pd.DataFrame:
        """Return the schema columns of the CSV file. The file may have other columns."""
        path = self._data_dir / relative_path
        try:
            columns = pd.read_csv(path, nrows=0).columns
            missing = [column for column in schema if column not in columns]
            if missing:
                raise InvalidDataError(f"{relative_path} has no column {', '.join(missing)}")
            return pd.read_csv(path, usecols=list(schema), dtype=dict(schema))[list(schema)]
        except (FileNotFoundError, ValueError, UnicodeDecodeError) as error:
            raise InvalidDataError(f"{relative_path} cannot be read: {error}") from error

    def list_csv_files(self) -> list[CsvFile]:
        """List every CSV file under the data folder. Read only the header of each file."""
        files = []
        for path in sorted(self._data_dir.rglob("*.csv")):
            try:
                column_count = len(pd.read_csv(path, nrows=0).columns)
            except (ValueError, UnicodeDecodeError):
                column_count = 0
            files.append(CsvFile(path.relative_to(self._data_dir).as_posix(), path.stat().st_size, column_count))
        return files
