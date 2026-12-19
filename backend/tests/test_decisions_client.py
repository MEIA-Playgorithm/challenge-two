import json

import httpx
import pytest

from ai.decisions_client import DecisionsClient
from errors import InvalidDataError


def make_client(handler: httpx.MockTransport) -> DecisionsClient:
    client = DecisionsClient("http://decisions.test")
    client._client = httpx.Client(base_url="http://decisions.test", transport=handler)
    return client


def test_genetic_algorithm_sends_the_problem_and_returns_the_answer() -> None:
    sent = []
    answer = {"choices": {"a": "play"}, "objective": 5.0, "feasible": True, "history": [5.0], "seconds": 0.01}

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json=answer)

    client = make_client(httpx.MockTransport(handle))
    items = [{"name": "a", "options": [{"name": "play", "value": 5, "uses": {"players": 1}}]}]
    limits = [{"resource": "players", "upper": 1}]
    settings = {"population": 40, "seed": 42}

    assert client.genetic_algorithm(items, limits, settings) == answer
    assert sent == [("/genetic-algorithm", {"items": items, "limits": limits, "settings": settings})]


def test_a_400_is_an_invalid_data_error() -> None:
    client = make_client(httpx.MockTransport(lambda _request: httpx.Response(400, json={"detail": "no option"})))

    with pytest.raises(InvalidDataError, match="no option"):
        client.genetic_algorithm([], [], {})


def test_another_error_is_raised() -> None:
    client = make_client(httpx.MockTransport(lambda _request: httpx.Response(500, json={"detail": "bad"})))

    with pytest.raises(httpx.HTTPStatusError):
        client.genetic_algorithm([], [], {})


def test_the_linear_program_ahp_and_topsis_go_to_their_routes() -> None:
    sent = []
    answers = {
        "/linear-program": {"status": "optimal", "objective": 2.0, "values": {"a": 1}, "seconds": 0.01},
        "/ahp": {"weights": [0.5, 0.5], "lambda_max": 2.0, "consistency_index": 0.0, "consistency_ratio": 0.0},
        "/topsis": {"closeness": [1.0, 0.0]},
    }

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json=answers[request.url.path])

    client = make_client(httpx.MockTransport(handle))
    constraints = [{"terms": {"a": 1}, "upper": 1}]

    assert client.linear_program(["a"], {"a": 2.0}, constraints) == answers["/linear-program"]
    assert client.ahp([[1, 1], [1, 1]]) == answers["/ahp"]
    assert client.topsis([[1.0], [0.0]], [1.0], [True]) == [1.0, 0.0]
    assert sent == [
        ("/linear-program", {"variables": ["a"], "maximize": {"a": 2.0}, "constraints": constraints}),
        ("/ahp", {"comparisons": [[1, 1], [1, 1]]}),
        ("/topsis", {"matrix": [[1.0], [0.0]], "weights": [1.0], "benefit": [True]}),
    ]
