from psycopg import sql

from config import GameDataSchema
from data.table_view import (
    CatalogueFile,
    CatalogueSource,
    ColumnInfo,
    ColumnSummary,
    PreparedTable,
    PreparedTableSummary,
    RawTable,
    RawTableSummary,
    TablePage,
    page_rows,
    row_values,
    summarize_columns,
)
from db import connect, read_frame
from errors import UnknownTableError
from features.player_features import player_feature_dtypes
from preparation.raw_data_repository import RawDataRepository
from preparation.raw_data_service import RawDataService
from settings import DatabaseSettings

# The order of the pages: the newest games first, then the primary key of database/init/schema.sql.
# A table with no date uses the season in the game number: "0022500741" is 2025, and "0029901189" is 1999.
# The first season is 1946, so 46 comes last and 45 (the year 2045) comes first.
NEWEST_SEASON = "(CAST(SUBSTR(game_id, 4, 2) AS INTEGER) + 54) %% 100 DESC, game_id DESC"
PAGE_ORDER = {
    "games": sql.SQL("game_date DESC NULLS LAST, game_id"),
    "team_games": sql.SQL(f"{NEWEST_SEASON}, team_id"),
    "player_games": sql.SQL(f"{NEWEST_SEASON}, player_id"),
    "game_features": sql.SQL("game_date DESC NULLS LAST, game_id"),
    "player_features": sql.SQL("game_date DESC NULLS LAST, game_id, player_id"),
    "schedule": sql.SQL("game_date DESC NULLS LAST, game_id"),
    "teams": sql.SQL("team_id"),
    "injury_reports": sql.SQL("game_date DESC NULLS LAST, game_id, team_id, person_id"),
}


def to_columns(dtypes: dict[str, str]) -> list[ColumnInfo]:
    return [ColumnInfo(name, dtype) for name, dtype in dtypes.items()]


class TableService:
    """Browse the raw tables, the clean tables and the feature tables of the Data page, and the CSV catalogue."""

    def __init__(
        self,
        game_data_schema: GameDataSchema,
        raw_data_repository: RawDataRepository,
        raw_data_service: RawDataService,
        database: DatabaseSettings,
    ) -> None:
        self._repository = raw_data_repository
        self._raw_data = raw_data_service
        self._database = database
        schema = game_data_schema
        self._raw_tables = [
            RawTable("games", schema.games_file, to_columns(schema.raw_games)),
            RawTable("team_statistics", schema.team_statistics_file, to_columns(schema.raw_team_statistics)),
            RawTable("player_statistics", schema.player_statistics_file, to_columns(schema.raw_player_statistics)),
            RawTable("players", schema.players_file, to_columns(schema.raw_players)),
        ]
        self._prepared_tables = {
            "processed": [
                PreparedTable("games", to_columns(schema.games)),
                PreparedTable("team_games", to_columns(schema.team_games)),
                PreparedTable("player_games", to_columns(schema.player_games)),
                PreparedTable("schedule", to_columns(schema.schedule)),
                PreparedTable("teams", to_columns(schema.teams)),
                PreparedTable("injury_reports", to_columns(schema.injury_reports)),
            ],
            "features": [
                PreparedTable("game_features", to_columns(schema.features)),
                PreparedTable("player_features", to_columns(player_feature_dtypes(schema))),
            ],
        }
        self._catalogue: list[CatalogueSource] | None = None
        self._raw_summaries: dict[str, RawTableSummary] = {}

    def catalogue(self) -> list[CatalogueSource]:
        if self._catalogue is None:
            table_names = {table.file: table.name for table in self._raw_tables}
            files: dict[str, list[CatalogueFile]] = {}
            for csv_file in self._repository.list_csv_files():
                source = csv_file.path.split("/")[0]
                table = table_names.get(csv_file.path)
                files.setdefault(source, []).append(
                    CatalogueFile(csv_file.path, csv_file.size_bytes, csv_file.column_count, table)
                )
            self._catalogue = [
                CatalogueSource(name, sum(f.size_bytes for f in source_files), source_files)
                for name, source_files in sorted(files.items())
            ]
        return self._catalogue

    def list_raw_tables(self) -> list[RawTable]:
        return self._raw_tables

    def raw_summary(self, name: str) -> RawTableSummary:
        if name not in self._raw_summaries:
            table = self._find_raw(name)
            frame = self._raw_data.frame(name)
            columns = summarize_columns(frame, table.columns)
            self._raw_summaries[name] = RawTableSummary(table.name, table.file, len(frame), columns)
        return self._raw_summaries[name]

    def raw_rows(self, name: str, limit: int, offset: int) -> TablePage:
        table = self._find_raw(name)
        frame = self._raw_data.frame(name)
        return TablePage(
            table.name, len(frame), limit, offset, [c.name for c in table.columns], page_rows(frame, limit, offset)
        )

    def list_tables(self, group: str) -> list[PreparedTable]:
        return self._prepared_tables[group]

    def summary(self, group: str, name: str) -> PreparedTableSummary:
        table = self._find(group, name)
        # One query: the row count, then the number of missing values of each column. The names come from the schema.
        missing = sql.SQL(", ").join(
            sql.SQL("COUNT(*) - COUNT({0}) AS {0}").format(sql.Identifier(column.name)) for column in table.columns
        )
        query = sql.SQL("SELECT COUNT(*), {} FROM {}").format(missing, sql.Identifier(name))
        with connect(self._database) as conn:
            counts = conn.execute(query).fetchone()
        if counts is None:
            raise RuntimeError("COUNT returned no row")
        row_count = counts[0]
        columns = [
            ColumnSummary(column.name, column.dtype, missing_count, missing_count / row_count if row_count else 0.0)
            for column, missing_count in zip(table.columns, counts[1:], strict=True)
        ]
        return PreparedTableSummary(table.name, row_count, columns)

    def rows(self, group: str, name: str, limit: int, offset: int) -> TablePage:
        table = self._find(group, name)
        dtypes = {column.name: column.dtype for column in table.columns}
        with connect(self._database) as conn:
            count_row = conn.execute(sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(name))).fetchone()
            if count_row is None:
                raise RuntimeError("COUNT returned no row")
            total = count_row[0]
            query = sql.SQL("SELECT * FROM {} ORDER BY {} LIMIT %s OFFSET %s").format(
                sql.Identifier(name), PAGE_ORDER[name]
            )
            page = read_frame(conn, query, (limit, offset), dtypes)
        return TablePage(table.name, total, limit, offset, [c.name for c in table.columns], row_values(page))

    def _find_raw(self, name: str) -> RawTable:
        for table in self._raw_tables:
            if table.name == name:
                return table
        raise UnknownTableError(name)

    def _find(self, group: str, name: str) -> PreparedTable:
        for table in self._prepared_tables[group]:
            if table.name == name:
                return table
        raise UnknownTableError(name)
