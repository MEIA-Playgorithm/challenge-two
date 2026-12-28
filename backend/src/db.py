"""Plain PostgreSQL access: connect, write the rows of a frame into a table and read a query into a frame.

The tables are defined in database/init/schema.sql.
"""

from typing import LiteralString

import pandas as pd
import psycopg
from psycopg import sql

from errors import ServiceDownError
from settings import DatabaseSettings


def connect(database: DatabaseSettings, timeout: int | None = None) -> psycopg.Connection:
    """Open a connection. Use it in a with block: it commits and closes at the end. A timeout is in seconds."""
    try:
        return psycopg.connect(
            host=database.host,
            port=database.port,
            dbname=database.name,
            user=database.user,
            password=database.password,
            connect_timeout=timeout,
        )
    except psycopg.OperationalError as error:
        raise ServiceDownError("database") from error


def write_table(conn: psycopg.Connection, name: str, frame: pd.DataFrame) -> None:
    """Empty the table and copy the rows of the frame into it. The columns of the frame are the columns of the table."""
    conn.execute(sql.SQL("TRUNCATE {}").format(sql.Identifier(name)))
    # A missing value is written as NULL.
    rows = frame.astype(object).where(frame.notna(), None)
    columns = sql.SQL(", ").join(sql.Identifier(column) for column in frame.columns)
    copy_query = sql.SQL("COPY {} ({}) FROM STDIN").format(sql.Identifier(name), columns)
    with conn.cursor() as cursor, cursor.copy(copy_query) as copy:
        for row in rows.itertuples(index=False, name=None):
            copy.write_row(row)


def read_frame(
    conn: psycopg.Connection, query: LiteralString | sql.Composed, params: tuple | None, dtypes: dict[str, str]
) -> pd.DataFrame:
    """Run the query and return the rows as a frame. dtypes gives the pandas dtype of each selected column."""
    cursor = conn.execute(query, params)
    names = [column.name for column in cursor.description or []]
    frame = pd.DataFrame(cursor.fetchall(), columns=names)
    return frame.astype({name: dtypes[name] for name in names})
