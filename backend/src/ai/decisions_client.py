"""The client of the decisions service: a genetic algorithm, a 0/1 linear program, AHP and TOPSIS.

See docs/DECISIONS_SERVICE.md.
"""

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

    def linear_program(self, variables: list[str], maximize: dict[str, float], constraints: list[dict]) -> dict:
        """Solve a 0/1 linear program to the exact optimum. Return status, objective, values and seconds."""
        response = self._client.post(
            "/linear-program", json={"variables": variables, "maximize": maximize, "constraints": constraints}
        )
        return self._read(response)

    def ahp(self, comparisons: list[list[float]]) -> dict:
        """Return the weights and the consistency of a pair matrix."""
        return self._read(self._client.post("/ahp", json={"comparisons": comparisons}))

    def topsis(self, matrix: list[list[float]], weights: list[float], benefit: list[bool]) -> list[float]:
        """Return the closeness of each row of the matrix to the ideal row (1 is best)."""
        response = self._client.post("/topsis", json={"matrix": matrix, "weights": weights, "benefit": benefit})
        return self._read(response)["closeness"]

    def _read(self, response: httpx.Response) -> dict:
        # The service answers status 400 for a request that breaks its rules, for example an item with no option.
        if response.status_code == httpx.codes.BAD_REQUEST:
            raise InvalidDataError(str(response.json().get("detail")))
        response.raise_for_status()
        return response.json()
