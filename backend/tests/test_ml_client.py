import json

import httpx
import pytest

from ai.ml_client import MlClient
from errors import InvalidDataError, ServiceDownError


def make_client(handler: httpx.MockTransport) -> MlClient:
    client = MlClient("http://ml.test")
    client._client = httpx.Client(base_url="http://ml.test", transport=handler)
    return client


def test_train_sends_the_data_with_missing_values_as_null_and_returns_the_model() -> None:
    sent = []
    model = {"algorithm": "ridge", "features": ["a"], "targets": ["y"]}

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json=model)

    client = make_client(httpx.MockTransport(answer))

    assert client.train("ridge", ["a"], ["y"], [[1.0], [float("nan")]], [[2.0], [3.0]]) == model
    body = {"algorithm": "ridge", "features": ["a"], "targets": ["y"]}
    assert sent == [("/train", {**body, "inputs": [[1.0], [None]], "outputs": [[2.0], [3.0]]})]


def test_predict_sends_the_model_and_returns_the_predictions() -> None:
    sent = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"predictions": [[0.6], [0.4]]})

    client = make_client(httpx.MockTransport(answer))

    assert client.predict({"features": ["a"]}, [[1.0], [float("nan")]]) == [[0.6], [0.4]]
    assert sent == [("/predict", {"model": {"features": ["a"]}, "inputs": [[1.0], [None]]})]


def test_a_400_is_an_invalid_data_error() -> None:
    client = make_client(httpx.MockTransport(lambda _request: httpx.Response(400, json={"detail": "no rows"})))

    with pytest.raises(InvalidDataError, match="no rows"):
        client.predict({}, [])


def test_another_error_is_raised() -> None:
    client = make_client(httpx.MockTransport(lambda _request: httpx.Response(500, json={"detail": "bad"})))

    with pytest.raises(httpx.HTTPStatusError):
        client.check(2)


def test_a_service_that_does_not_answer_is_a_service_down_error() -> None:
    def refuse(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    with pytest.raises(ServiceDownError, match="ML service"):
        make_client(httpx.MockTransport(refuse)).predict({}, [])


def test_optional_training_settings_and_sparse_routes_preserve_numeric_contract() -> None:
    sent = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"predictions": [[2.0]]})

    client = make_client(httpx.MockTransport(answer))
    client.train("ridge", ["x"], ["y"], [[1.0]], [[2.0]], parameters={"alpha": 100}, task="regression")
    assert sent[-1][1]["parameters"] == {"alpha": 100}
    assert sent[-1][1]["task"] == "regression"
    client.train_sparse([{"x": 1.0}], [2.0], 100)
    assert sent[-1] == ("/train/sparse-ridge", {"inputs": [{"x": 1.0}], "outputs": [2.0], "alpha": 100})
    assert client.predict_sparse({"features": ["x"]}, [{"x": 1.0}]) == [[2.0]]
    assert sent[-1][0] == "/predict/sparse"
