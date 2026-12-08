"""Summarise a table and cut a page of rows. The raw tables and the prepared tables share these steps."""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class ColumnInfo:
    name: str
    dtype: str


@dataclass(frozen=True)
class RawTable:
    name: str
    file: str
    columns: list[ColumnInfo]


@dataclass(frozen=True)
class ColumnSummary:
    name: str
    dtype: str
    missing_count: int
    missing_share: float


@dataclass(frozen=True)
class RawTableSummary:
    name: str
    file: str
    row_count: int
    columns: list[ColumnSummary]


@dataclass(frozen=True)
class PreparedTable:
    name: str
    columns: list[ColumnInfo]


@dataclass(frozen=True)
class PreparedTableSummary:
    name: str
    row_count: int
    columns: list[ColumnSummary]


@dataclass(frozen=True)
class TablePage:
    name: str
    total: int
    limit: int
    offset: int
    columns: list[str]
    rows: list[list[str | int | float | None]]


@dataclass(frozen=True)
class CatalogueFile:
    path: str
    size_bytes: int
    column_count: int
    table: str | None


@dataclass(frozen=True)
class CatalogueSource:
    name: str
    size_bytes: int
    files: list[CatalogueFile]


def summarize_columns(frame: pd.DataFrame, columns: list[ColumnInfo]) -> list[ColumnSummary]:
    row_count = len(frame)
    summaries = []
    for column in columns:
        missing_count = int(frame[column.name].isna().sum())
        missing_share = missing_count / row_count if row_count else 0.0
        summaries.append(ColumnSummary(column.name, column.dtype, missing_count, missing_share))
    return summaries


def page_rows(frame: pd.DataFrame, limit: int, offset: int) -> list[list[str | int | float | None]]:
    """Return the rows of one page of the frame as plain values."""
    return row_values(frame.iloc[offset : offset + limit])


def row_values(page: pd.DataFrame) -> list[list[str | int | float | None]]:
    """Return the rows as plain values. A date is an ISO string and a missing value is None."""
    page = page.copy()
    for name in page.select_dtypes("datetime").columns:
        page[name] = page[name].dt.strftime("%Y-%m-%d")
    page = page.astype(object)
    return page.where(page.notna(), None).values.tolist()
