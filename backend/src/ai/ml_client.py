"""The client of the ML service: it trains a model and predicts with it. See docs/ML_SERVICE.md."""

import httpx
import pandas as pd

from errors import InvalidDataError


def without_nan(rows: list[list[float]]) -> list[list[float | None]]:
    """Turn each missing value (NaN) into None, which is null in JSON."""
    return [[None if pd.isna(value) else value for value in row] for row in rows]


class MlClient:
    def __init__(self, base_url: str) -> None:
        # Training can take minutes, so allow up to 30 minutes for one call.
        self._client = httpx.Client(base_url=base_url, timeout=1800)

    def train(
        self,
        algorithm: str,
        features: list[str],
        targets: list[str],
        inputs: list[list[float]],
        outputs: list[list[float]],
    ) -> dict:
        """Fit a model and return it. The service keeps nothing."""
        response = self._client.post(
            "/train",
            json={
                "algorithm": algorithm,
                "features": features,
                "targets": targets,
                "inputs": without_nan(inputs),
                "outputs": without_nan(outputs),
            },
        )
        return self._read(response)

    def predict(self, model: dict, inputs: list[list[float]]) -> list[list[float]]:
        """Return one list for each row, with one value for each target of the model."""
        response = self._client.post("/predict", json={"model": model, "inputs": without_nan(inputs)})
        return self._read(response)["predictions"]

    def check(self, timeout: float) -> None:
        """Raise an httpx error when the service does not answer. The service has no health route, so ask for its API description."""
        self._client.get("/openapi.json", timeout=timeout).raise_for_status()

    def _read(self, response: httpx.Response) -> dict:
        # The service answers status 400 for a request that makes no sense, for example one with no rows.
        if response.status_code == httpx.codes.BAD_REQUEST:
            raise InvalidDataError(str(response.json().get("detail")))
        response.raise_for_status()
        return response.json()
