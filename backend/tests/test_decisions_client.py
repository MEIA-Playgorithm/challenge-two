import json

import httpx
import pytest

from ai.decisions_client import DecisionsClient
from errors import InvalidDataError


def make_client(handler: httpx.MockTransport) -> DecisionsClient:
    client = DecisionsClient("http://decisions.test")
    client._client = httpx.Client(base_url="http://decisions.test", transport=handler)
    return client


def test_ahp_sends_the_matrix_and_returns_the_answer() -> None:
    sent = []
    answer = {
        "weights": [0.5, 0.5],
        "lambda_max": 2.0,
        "consistency_index": 0.0,
        "consistency_ratio": 0.0,
        "consistent": True,
    }

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json=answer)

    client = make_client(httpx.MockTransport(handle))

    assert client.ahp([[1, 1], [1, 1]]) == answer
    assert sent == [("/ahp", {"comparisons": [[1, 1], [1, 1]]})]


def test_topsis_sends_the_matrix_and_returns_the_closeness() -> None:
    sent = []

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"closeness": [0.8, 0.2]})

    client = make_client(httpx.MockTransport(handle))

    assert client.topsis([[1.0, 2.0], [0.5, 1.0]], [0.7, 0.3], [True, False]) == [0.8, 0.2]
    assert sent == [("/topsis", {"matrix": [[1.0, 2.0], [0.5, 1.0]], "weights": [0.7, 0.3], "benefit": [True, False]})]


def test_linear_program_sends_the_problem_and_returns_the_answer() -> None:
    sent = []
    answer = {"status": "optimal", "objective": 3.0, "values": {"a": 1, "b": 0}, "seconds": 0.01}

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json=answer)

    client = make_client(httpx.MockTransport(handle))
    constraints = [{"terms": {"a": 1, "b": 1}, "upper": 1}]

    assert client.linear_program(["a", "b"], {"a": 3.0}, constraints) == answer
    assert sent == [("/linear-program", {"variables": ["a", "b"], "maximize": {"a": 3.0}, "constraints": constraints})]


def test_a_400_is_an_invalid_data_error() -> None:
    client = make_client(httpx.MockTransport(lambda _request: httpx.Response(400, json={"detail": "not reciprocal"})))

    with pytest.raises(InvalidDataError, match="not reciprocal"):
        client.ahp([[1, 2], [1, 1]])


def test_another_error_is_raised() -> None:
    client = make_client(httpx.MockTransport(lambda _request: httpx.Response(500, json={"detail": "bad"})))

    with pytest.raises(httpx.HTTPStatusError):
        client.topsis([[1.0]], [1.0], [True])
