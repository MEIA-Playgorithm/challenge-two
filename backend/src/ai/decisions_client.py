"""The client of the decisions service: it runs a genetic algorithm and an MDP. See docs/DECISIONS_SERVICE.md."""

import httpx

from ai.service_client import service_client
from errors import InvalidDataError, ServiceDownError


class DecisionsClient:
    def __init__(self, base_url: str) -> None:
        self._client = service_client(base_url, timeout=300)

    def genetic_algorithm(self, items: list[dict], limits: list[dict]) -> dict:
        """Choose 1 option for each item. Return choices, value, feasible and history. See the contract."""
        return self._post("/genetic-algorithm", {"items": items, "limits": limits})

    def mdp(self, start: str, states: dict[str, dict]) -> dict:
        """Find the best action of each state that start reaches. Return policy and values. See the contract."""
        return self._post("/mdp", {"start": start, "states": states})

    def check(self, timeout: float) -> None:
        """Raise an httpx error when the service does not answer. The service has no health route, so ask for its API description."""
        self._client.get("/openapi.json", timeout=timeout).raise_for_status()

    def _post(self, path: str, body: dict) -> dict:
        try:
            response = self._client.post(path, json=body)
        except httpx.TransportError as error:
            raise ServiceDownError("decisions service") from error
        # The service answers status 400 for a request that breaks its rules, for example an item with no option.
        if response.status_code == httpx.codes.BAD_REQUEST:
            raise InvalidDataError(str(response.json().get("detail")))
        response.raise_for_status()
        return response.json()
