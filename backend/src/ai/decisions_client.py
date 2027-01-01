"""The client of the decisions service: it runs a genetic algorithm and an MDP. See docs/DECISIONS_SERVICE.md."""

from hashlib import sha256
from json import dumps

import httpx

from ai.decision.request_cache import RequestCache
from ai.service_client import service_client
from errors import InvalidDataError, ServiceDownError

# The pages of a game ask for the same plans again and again. A search takes about 1 second and its answer about 5 KB.
SEARCHES_KEPT = 2048
# The answer of an MDP holds each of its states, so fewer of them stay.
MDPS_KEPT = 128


class DecisionsClient:
    """The service gives the same answer to the same problem (its searches start from a fixed seed), so answers are kept.

    Nobody may change an answer: the next caller gets the same object.
    """

    def __init__(self, base_url: str) -> None:
        self._client = service_client(base_url, timeout=300)
        self._searches: RequestCache[dict] = RequestCache(SEARCHES_KEPT)
        self._mdps: RequestCache[dict] = RequestCache(MDPS_KEPT)

    def genetic_algorithm(self, items: list[dict], limits: list[dict]) -> dict:
        """Choose 1 option for each item. Return choices, value, feasible and history. See the contract."""
        return self._kept(self._searches, "/genetic-algorithm", {"items": items, "limits": limits})

    def mdp(self, start: str, states: dict[str, dict]) -> dict:
        """Find the best action of each state that start reaches. Return policy and values. See the contract."""
        return self._kept(self._mdps, "/mdp", {"start": start, "states": states})

    def check(self, timeout: float) -> None:
        """Raise an httpx error when the service does not answer. The service has no health route, so ask for its API description."""
        self._client.get("/openapi.json", timeout=timeout).raise_for_status()

    def _kept(self, cache: RequestCache[dict], path: str, body: dict) -> dict:
        # The order of the items can change the search, so the key keeps it.
        problem = sha256(dumps(body).encode()).digest()
        return cache.get((problem,), lambda: self._post(path, body))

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
