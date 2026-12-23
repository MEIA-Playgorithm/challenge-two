import pytest
from fastapi.testclient import TestClient

from ai.decision.priorities import Pair, Weights, ahp, priority_weights
from conftest import FIXTURE_RAW, FakeDecisionsClient, FakeMlClient, make_settings
from errors import InvalidDataError
from main import create_app


def test_equal_priorities_give_the_standard_weights() -> None:
    weights = {"points": 1.0, "rebounds_total": 1.2, "assists": 1.5}

    assert priority_weights(weights, "balanced") == pytest.approx(weights)
    assert priority_weights(weights, Weights(1.0, 0.0, 0.0)) == {"points": 3.0, "rebounds_total": 0.0, "assists": 0.0}


def test_consistent_pairs_give_their_ratios() -> None:
    result = ahp([Pair("points", "rebounds", 2), Pair("points", "assists", 4), Pair("rebounds", "assists", 2)])

    assert [result.weights.points, result.weights.rebounds, result.weights.assists] == pytest.approx(
        [4 / 7, 2 / 7, 1 / 7]
    )
    assert (result.cr, result.consistent) == (0.0, True)


def test_pairs_that_form_a_circle_are_not_consistent() -> None:
    result = ahp([Pair("points", "rebounds", 9), Pair("rebounds", "assists", 9), Pair("assists", "points", 9)])

    assert result.cr > 0.1
    assert not result.consistent


def test_a_stat_compared_with_itself_is_invalid() -> None:
    with pytest.raises(InvalidDataError):
        ahp([Pair("points", "points", 2)])


def test_the_priority_routes() -> None:
    client = TestClient(create_app(make_settings(FIXTURE_RAW), FakeMlClient(), FakeDecisionsClient()))

    names = [profile["name"] for profile in client.get("/priorities/profiles").json()]
    assert names == ["balanced", "scoring", "rebounding", "playmaking"]
    pair = {"a": "points", "b": "assists", "value": 3}
    assert client.post("/priorities/ahp", json={"pairs": [pair]}).json()["name"] == "custom"
    assert client.post("/priorities/ahp", json={"pairs": [{**pair, "value": 10}]}).status_code == 422
