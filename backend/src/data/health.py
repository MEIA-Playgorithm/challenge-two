"""Health: the status of the service."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Health:
    status: str
    version: str


class HealthService:
    def __init__(self, version: str) -> None:
        self._version = version

    def check(self) -> Health:
        return Health(status="ok", version=self._version)
