import json

import httpx
import pandas as pd
import pytest

from ai.ml_client import MlClient, feature_rows
from errors import ModelNotFoundError


def make_client(handler: httpx.MockTransport) -> MlClient:
    client = MlClient("http://ml.test")
    client._client = httpx.Client(base_url="http://ml.test", transport=handler)
    return client


def test_predict_sends_the_rows_and_returns_the_predictions() -> None:
    sent = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"name": "game_result", "predictions": [[0.6], [0.4]]})

    client = make_client(httpx.MockTransport(answer))

    assert client.predict("game_result", [{"a": 1.0}, {"a": None}]) == [[0.6], [0.4]]
    assert sent == [("/models/game_result/predict", {"rows": [{"a": 1.0}, {"a": None}]})]


def test_a_404_is_a_model_not_found_error() -> None:
    client = make_client(httpx.MockTransport(lambda _request: httpx.Response(404, json={"detail": "no"})))

    with pytest.raises(ModelNotFoundError):
        client.get_model("missing")


def test_another_error_is_raised() -> None:
    client = make_client(httpx.MockTransport(lambda _request: httpx.Response(400, json={"detail": "bad"})))

    with pytest.raises(httpx.HTTPStatusError):
        client.train({})


def test_missing_values_become_none() -> None:
    frame = pd.DataFrame({"a": [1.0, float("nan")], "b": [2, 3], "c": [9, 9]})

    rows = feature_rows(frame, ["a", "b"])

    assert rows == [{"a": 1.0, "b": 2}, {"a": None, "b": 3}]
    json.dumps(rows, allow_nan=False)
