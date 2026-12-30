"""The saved model versions, in the table model_versions. A version is never overwritten or deleted."""

from dataclasses import asdict

from psycopg.rows import class_row
from psycopg.types.json import Jsonb

from ai.training.training import ModelVersion
from db import connect
from errors import ModelNotFoundError
from settings import DatabaseSettings

# The next version of the name. The first version of a name is active.
SAVE = """
    INSERT INTO model_versions (
        name, version, active, data, algorithm, features, targets, first_season, validation_season, test_season,
        rows, validation, test, residual_std, model, evidence
    )
    SELECT
        %(name)s, COALESCE(MAX(version), 0) + 1, COUNT(*) = 0, %(data)s, %(algorithm)s, %(features)s, %(targets)s,
        %(first_season)s, %(validation_season)s, %(test_season)s,
        %(rows)s, %(validation)s, %(test)s, %(residual_std)s, %(model)s,
        %(evidence)s
    FROM model_versions WHERE name = %(name)s
    RETURNING *
"""


class ModelRepository:
    def __init__(self, database: DatabaseSettings) -> None:
        self._database = database

    def save(self, model: ModelVersion) -> ModelVersion:
        """Save a new version and return it as saved."""
        values = asdict(model)
        for column in ("rows", "validation", "test", "residual_std", "model", "evidence"):
            values[column] = Jsonb(values[column])
        with connect(self._database) as conn, conn.cursor(row_factory=class_row(ModelVersion)) as cursor:
            return cursor.execute(SAVE, values).fetchall()[0]

    def active_model(self, name: str) -> ModelVersion:
        with connect(self._database) as conn, conn.cursor(row_factory=class_row(ModelVersion)) as cursor:
            model = cursor.execute("SELECT * FROM model_versions WHERE name = %s AND active", (name,)).fetchone()
        if model is None:
            raise ModelNotFoundError(name)
        return model

    def active_models(self, timeout: int | None = None) -> list[ModelVersion]:
        """Return the active version of each model, by name. A timeout in seconds limits the connection."""
        with connect(self._database, timeout) as conn, conn.cursor(row_factory=class_row(ModelVersion)) as cursor:
            return cursor.execute("SELECT * FROM model_versions WHERE active ORDER BY name").fetchall()

    def versions(self, name: str) -> list[ModelVersion]:
        """Return every version of a model, newest first."""
        with connect(self._database) as conn, conn.cursor(row_factory=class_row(ModelVersion)) as cursor:
            query = "SELECT * FROM model_versions WHERE name = %s ORDER BY version DESC"
            return cursor.execute(query, (name,)).fetchall()

    def active_version(self, name: str) -> int | None:
        """Return the number of the active version of a model, without the model. None: no version is active."""
        with connect(self._database) as conn:
            query = "SELECT version FROM model_versions WHERE name = %s AND active"
            row = conn.execute(query, (name,)).fetchone()
        return None if row is None else row[0]

    def version_numbers(self, name: str) -> tuple[int, ...]:
        """Return the number of every version of a model, without the models."""
        with connect(self._database) as conn:
            query = "SELECT version FROM model_versions WHERE name = %s ORDER BY version"
            return tuple(version for (version,) in conn.execute(query, (name,)).fetchall())

    def activate(self, name: str, version: int) -> ModelVersion:
        """Make this version the active one of the model. An error rolls the whole change back."""
        with connect(self._database) as conn, conn.cursor(row_factory=class_row(ModelVersion)) as cursor:
            cursor.execute("UPDATE model_versions SET active = false WHERE name = %s AND active", (name,))
            query = "UPDATE model_versions SET active = true WHERE name = %s AND version = %s RETURNING *"
            model = cursor.execute(query, (name, version)).fetchone()
            if model is None:
                raise ModelNotFoundError(f"{name} version {version}")
        return model
