"""The client of the decisions service: it runs a genetic algorithm. See docs/DECISIONS_SERVICE.md."""

import httpx

from errors import InvalidDataError


class DecisionsClient:
    def __init__(self, base_url: str) -> None:
        self._client = httpx.Client(base_url=base_url, timeout=60)

    def genetic_algorithm(self, items: list[dict], limits: list[dict], settings: dict) -> dict:
        """Choose 1 option for each item. Return choices, objective, feasible, history and seconds. See the contract."""
        response = self._client.post(
            "/genetic-algorithm", json={"items": items, "limits": limits, "settings": settings}
        )
        return self._read(response)

    def check(self, timeout: float) -> None:
        """Raise an httpx error when the service does not answer. The service has no health route, so ask for its API description."""
        self._client.get("/openapi.json", timeout=timeout).raise_for_status()

    def _read(self, response: httpx.Response) -> dict:
        # The service answers status 400 for a request that breaks its rules, for example an item with no option.
        if response.status_code == httpx.codes.BAD_REQUEST:
            raise InvalidDataError(str(response.json().get("detail")))
        response.raise_for_status()
        return response.json()
