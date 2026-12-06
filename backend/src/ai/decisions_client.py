"""The client of the decisions service: it runs AHP, TOPSIS and a 0/1 linear program. See docs/DECISIONS_SERVICE.md."""

import httpx

from errors import InvalidDataError


class DecisionsClient:
    def __init__(self, base_url: str) -> None:
        # An exact linear program can take a while, so allow up to 5 minutes for one call.
        self._client = httpx.Client(base_url=base_url, timeout=300)

    def ahp(self, comparisons: list[list[float]]) -> dict:
        """Return the weights and the consistency of a pair matrix: weights, lambda_max, consistency_index, consistency_ratio and consistent."""
        response = self._client.post("/ahp", json={"comparisons": comparisons})
        return self._read(response)

    def topsis(self, matrix: list[list[float]], weights: list[float], benefit: list[bool]) -> list[float]:
        """Return the closeness of each row, from 0 to 1. 1 is best."""
        response = self._client.post("/topsis", json={"matrix": matrix, "weights": weights, "benefit": benefit})
        return self._read(response)["closeness"]

    def linear_program(self, variables: list[str], maximize: dict[str, float], constraints: list[dict]) -> dict:
        """Solve a 0/1 linear program. Return status, objective, values and seconds. See the contract."""
        request = {"variables": variables, "maximize": maximize, "constraints": constraints}
        response = self._client.post("/linear-program", json=request)
        return self._read(response)

    def _read(self, response: httpx.Response) -> dict:
        # The service answers status 400 for a request that breaks its rules, for example a pair matrix that is not reciprocal.
        if response.status_code == httpx.codes.BAD_REQUEST:
            raise InvalidDataError(str(response.json().get("detail")))
        response.raise_for_status()
        return response.json()
