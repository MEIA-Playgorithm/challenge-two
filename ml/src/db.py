"""Plain PostgreSQL access: connect and read the rows of a table into a frame. The service never writes."""

import pandas as pd
import psycopg
from psycopg import sql

from settings import DatabaseSettings


def connect(database: DatabaseSettings) -> psycopg.Connection:
    """Open a connection. Use it in a with block: it commits and closes at the end."""
    return psycopg.connect(
        host=database.host, port=database.port, dbname=database.name, user=database.user, password=database.password
    )


def read_frame(
    database: DatabaseSettings, table: str, columns: list[str], split_column: str, last_value: float
) -> pd.DataFrame:
    """Read the named columns of the rows with split_column <= last_value. Every column is read as float."""
    query = sql.SQL("SELECT {} FROM {} WHERE {} <= %s").format(
        sql.SQL(", ").join(sql.Identifier(column) for column in columns),
        sql.Identifier(table),
        sql.Identifier(split_column),
    )
    with connect(database) as conn:
        rows = conn.execute(query, (last_value,)).fetchall()
    return pd.DataFrame(rows, columns=columns).astype(float)
