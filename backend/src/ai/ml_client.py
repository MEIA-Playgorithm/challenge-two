"""The client of the ML service: it trains and serves the models. See docs/ML_SERVICE.md."""

import httpx
import pandas as pd

from errors import ModelNotFoundError


def feature_rows(features: pd.DataFrame, columns: list[str]) -> list[dict]:
    """Return one dict for each row, with the given columns. A missing value (NaN) becomes None, which is null in JSON."""
    selected = features[columns]
    return selected.astype(object).where(selected.notna(), None).to_dict("records")


class MlClient:
    def __init__(self, base_url: str) -> None:
        # Training can take minutes, so allow up to 30 minutes for one call.
        self._client = httpx.Client(base_url=base_url, timeout=1800)

    def train(self, request: dict) -> dict:
        """Train and store a model. Return its ModelSummary."""
        response = self._client.post("/train", json=request)
        response.raise_for_status()
        return response.json()

    def get_model(self, name: str) -> dict:
        """Return the ModelSummary of a stored model."""
        response = self._client.get(f"/models/{name}")
        return self._read(response, name)

    def list_models(self, timeout: float | None = None) -> list[dict]:
        """Return the summaries of the stored models. A timeout in seconds replaces the long default one."""
        response = self._client.get("/models", timeout=timeout or httpx.USE_CLIENT_DEFAULT)
        response.raise_for_status()
        return response.json()

    def predict(self, name: str, rows: list[dict]) -> list[list[float]]:
        """Return one list of predictions for each row. A regressor gives one value for each target."""
        response = self._client.post(f"/models/{name}/predict", json={"rows": rows})
        return self._read(response, name)["predictions"]

    def _read(self, response: httpx.Response, name: str) -> dict:
        if response.status_code == httpx.codes.NOT_FOUND:
            raise ModelNotFoundError(name)
        response.raise_for_status()
        return response.json()
