"""Health: the status of the service, of the services it calls and of the models."""

from dataclasses import dataclass

import httpx
import psycopg

from ai.decisions_client import DecisionsClient
from ai.ml_client import MlClient
from db import connect
from settings import DatabaseSettings

# The health route must answer fast, also when a service is down.
CHECK_TIMEOUT = 2


@dataclass(frozen=True)
class ServiceStatus:
    ml: bool
    decisions: bool
    database: bool


@dataclass(frozen=True)
class Health:
    status: str
    version: str
    services: ServiceStatus
    models: dict[str, bool]


class HealthService:
    """Check the ML service, the decisions service and the database. A check never raises: a failure gives False."""

    def __init__(
        self,
        version: str,
        ml_client: MlClient,
        decisions_client: DecisionsClient,
        database: DatabaseSettings,
        model_names: list[str],
    ) -> None:
        self._version = version
        self._ml = ml_client
        self._decisions = decisions_client
        self._database = database
        self._model_names = model_names

    def check(self) -> Health:
        stored = self._stored_models()
        services = ServiceStatus(
            ml=stored is not None,
            decisions=self._decisions_up(),
            database=self._database_up(),
        )
        models = {name: name in (stored or []) for name in self._model_names}
        status = "ok" if services.ml and services.decisions and services.database else "degraded"
        return Health(status, self._version, services, models)

    def _stored_models(self) -> list[str] | None:
        """Return the names of the models of the ML service, or None when the service does not answer."""
        try:
            return [model["name"] for model in self._ml.list_models(CHECK_TIMEOUT)]
        except (httpx.HTTPError, ValueError, KeyError):
            return None

    def _decisions_up(self) -> bool:
        try:
            self._decisions.check(CHECK_TIMEOUT)
        except httpx.HTTPError:
            return False
        return True

    def _database_up(self) -> bool:
        try:
            with connect(self._database, CHECK_TIMEOUT) as conn:
                conn.execute("SELECT 1")
        except psycopg.Error:
            return False
        return True
