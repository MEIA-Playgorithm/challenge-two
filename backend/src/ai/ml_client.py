"""The client of the ML service: it trains a model and predicts with it. See docs/ML_SERVICE.md."""

import httpx
import pandas as pd

from ai.service_client import service_client
from errors import InvalidDataError, ServiceDownError


def without_nan(rows: list[list[float]]) -> list[list[float | None]]:
    """Turn each missing value (NaN) into None, which is null in JSON."""
    return [[None if pd.isna(value) else value for value in row] for row in rows]


class MlClient:
    def __init__(self, base_url: str) -> None:
        # Training can take minutes, so allow up to 30 minutes for one call.
        self._client = service_client(base_url, timeout=1800)

    def train(
        self,
        algorithm: str,
        features: list[str],
        targets: list[str],
        inputs: list[list[float]],
        outputs: list[list[float]],
        parameters: dict[str, float] | None = None,
        task: str | None = None,
    ) -> dict:
        """Fit a model and return it. The service keeps nothing."""
        return self._post(
            "/train",
            {
                "algorithm": algorithm,
                "features": features,
                "targets": targets,
                "inputs": without_nan(inputs),
                "outputs": without_nan(outputs),
                **({"parameters": parameters} if parameters is not None else {}),
                **({"task": task} if task is not None else {}),
            },
        )

    def train_sparse(self, inputs: list[dict[str, float]], outputs: list[float], alpha: float) -> dict:
        """Fit generic unscaled ridge on sparse indicator rows."""
        return self._post("/train/sparse-ridge", {"inputs": inputs, "outputs": outputs, "alpha": alpha})

    def predict_sparse(self, model: dict, inputs: list[dict[str, float]]) -> list[list[float]]:
        """Predict sparse rows using the fitted vocabulary."""
        return self._post("/predict/sparse", {"model": model, "inputs": inputs})["predictions"]

    def predict(self, model: dict, inputs: list[list[float]]) -> list[list[float]]:
        """Return one list for each row, with one value for each target of the model."""
        return self._post("/predict", {"model": model, "inputs": without_nan(inputs)})["predictions"]

    def train_clusters(self, features: list[str], inputs: list[list[float]], clusters: int) -> dict:
        """Group the rows with k-means and return the model, with its centres and its map (PCA)."""
        return self._post("/clusters/train", {"features": features, "inputs": inputs, "clusters": clusters})

    def predict_clusters(self, model: dict, inputs: list[list[float]]) -> tuple[list[int], list[list[float]]]:
        """Return the group of each row, and its place on the 2 axes of the map."""
        answer = self._post("/clusters/predict", {"model": model, "inputs": inputs})
        return answer["clusters"], answer["places"]

    def check(self, timeout: float) -> None:
        """Raise an httpx error when the service does not answer. The service has no health route, so ask for its API description."""
        self._client.get("/openapi.json", timeout=timeout).raise_for_status()

    def _post(self, path: str, body: dict) -> dict:
        try:
            response = self._client.post(path, json=body)
        except httpx.TransportError as error:
            raise ServiceDownError("ML service") from error
        # The service answers status 400 for a request that makes no sense, for example one with no rows.
        if response.status_code == httpx.codes.BAD_REQUEST:
            raise InvalidDataError(str(response.json().get("detail")))
        response.raise_for_status()
        return response.json()
