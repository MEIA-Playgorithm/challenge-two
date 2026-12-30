import json

import httpx
import pytest

from ai.decisions_client import DecisionsClient
from errors import InvalidDataError, ServiceDownError


def make_client(handler: httpx.MockTransport) -> DecisionsClient:
    client = DecisionsClient("http://decisions.test")
    client._client = httpx.Client(base_url="http://decisions.test", transport=handler)
    return client


def test_genetic_algorithm_sends_the_problem_and_returns_the_answer() -> None:
    sent = []
    answer = {"choices": {"a": "play"}, "value": 5.0, "feasible": True, "history": [5.0]}

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json=answer)

    client = make_client(httpx.MockTransport(handle))
    items = [{"name": "a", "options": [{"name": "play", "value": 5, "uses": {"players": 1}}]}]
    limits = [{"resource": "players", "upper": 1}]

    assert client.genetic_algorithm(items, limits) == answer
    assert sent == [("/genetic-algorithm", {"items": items, "limits": limits})]


def test_mdp_sends_the_states_and_returns_the_answer() -> None:
    sent = []
    answer = {"policy": {"a": "go"}, "values": {"a": 1.0}}

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json=answer)

    states = {"a": {"go": {"reward": 1, "next": {}}}}

    assert make_client(httpx.MockTransport(handle)).mdp("a", states) == answer
    assert sent == [("/mdp", {"start": "a", "states": states})]


def test_a_400_is_an_invalid_data_error() -> None:
    client = make_client(httpx.MockTransport(lambda _request: httpx.Response(400, json={"detail": "no option"})))

    with pytest.raises(InvalidDataError, match="no option"):
        client.genetic_algorithm([], [])


def test_another_error_is_raised() -> None:
    client = make_client(httpx.MockTransport(lambda _request: httpx.Response(500, json={"detail": "bad"})))

    with pytest.raises(httpx.HTTPStatusError):
        client.genetic_algorithm([], [])


def test_a_service_that_does_not_answer_is_a_service_down_error() -> None:
    def refuse(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    with pytest.raises(ServiceDownError, match="decisions service"):
        make_client(httpx.MockTransport(refuse)).genetic_algorithm([], [])


def test_the_same_problem_goes_to_the_service_once() -> None:
    sent = []

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.path)
        return httpx.Response(200, json={"value": len(sent)})

    client = make_client(httpx.MockTransport(handle))

    assert client.genetic_algorithm([{"name": "a"}], []) == {"value": 1}
    assert client.genetic_algorithm([{"name": "a"}], []) == {"value": 1}
    assert client.genetic_algorithm([{"name": "b"}], []) == {"value": 2}
    assert client.mdp("a", {}) == {"value": 3}
    assert client.mdp("a", {}) == {"value": 3}


def test_a_failed_call_goes_to_the_service_again() -> None:
    answers = [httpx.Response(500), httpx.Response(200, json={"value": 1})]
    client = make_client(httpx.MockTransport(lambda _request: answers.pop(0)))

    with pytest.raises(httpx.HTTPStatusError):
        client.genetic_algorithm([], [])
    assert client.genetic_algorithm([], []) == {"value": 1}
