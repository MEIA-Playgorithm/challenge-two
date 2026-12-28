"""Health: the status of the service, of the services it calls and of the models."""

from dataclasses import dataclass

import httpx
import psycopg

from ai.decisions_client import DecisionsClient
from ai.ml_client import MlClient
from ai.training.model_repository import ModelRepository
from db import connect
from errors import ServiceDownError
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
        model_repository: ModelRepository,
        model_names: list[str],
    ) -> None:
        self._version = version
        self._ml = ml_client
        self._decisions = decisions_client
        self._database = database
        self._models = model_repository
        self._model_names = model_names

    def check(self) -> Health:
        active = self._active_models()
        services = ServiceStatus(
            ml=self._answers(self._ml),
            decisions=self._answers(self._decisions),
            database=self._database_up(),
        )
        models = {name: name in active for name in self._model_names}
        status = "ok" if services.ml and services.decisions and services.database else "degraded"
        return Health(status, self._version, services, models)

    def _active_models(self) -> list[str]:
        """Return the names of the models with an active version. The list is empty when the database is down."""
        try:
            return [model.name for model in self._models.active_models(CHECK_TIMEOUT)]
        except (psycopg.Error, ServiceDownError):
            return []

    def _answers(self, client: MlClient | DecisionsClient) -> bool:
        try:
            client.check(CHECK_TIMEOUT)
        except httpx.HTTPError:
            return False
        return True

    def _database_up(self) -> bool:
        try:
            with connect(self._database, CHECK_TIMEOUT) as conn:
                conn.execute("SELECT 1")
        except (psycopg.Error, ServiceDownError):
            return False
        return True
