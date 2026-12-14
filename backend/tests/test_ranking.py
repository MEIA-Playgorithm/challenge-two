from pathlib import Path

import pytest

from ai.decision.ranking_service import CRITERIA, criteria_values
from conftest import FakeDecisionsClient
from test_plan import LAST_GAME, TEAM, game_player, make_client


@pytest.fixture
def decisions() -> FakeDecisionsClient:
    return FakeDecisionsClient()


def test_the_criteria_values_of_a_player() -> None:
    values = criteria_values(game_player(fatigue=60.0, days_since_last_game=3, form=1.5, age=24.0))

    # Production 33.5, fatigue 60, 2 rest days, form 1.5 and youth 40 - 24.
    assert values == [pytest.approx(33.5), 60.0, 2.0, 1.5, 16.0]
    assert criteria_values(game_player(prediction=None)) is None
    unknown_age = criteria_values(game_player(age=None))
    assert unknown_age is not None
    assert unknown_age[-1] == 13


def test_the_criteria_route_gives_the_presets_with_their_ahp_weights(
    tmp_path: Path, decisions: FakeDecisionsClient
) -> None:
    client = make_client(tmp_path, 240, decisions)

    body = client.get("/planning/criteria").json()

    assert [criterion["key"] for criterion in body["criteria"]] == [c.key for c in CRITERIA]
    assert [preset["name"] for preset in body["presets"]] == ["Win now", "Rest stars", "Develop young"]
    for preset in body["presets"]:
        assert len(preset["comparisons"]) == len(CRITERIA)
        assert preset["weights"] == [0.2] * 5
    assert len(decisions.calls["ahp"]) == 3


def test_the_ranking_route_sends_the_criteria_to_topsis(tmp_path: Path, decisions: FakeDecisionsClient) -> None:
    client = make_client(tmp_path, 240, decisions)

    response = client.post(f"/season/{TEAM}/games/{LAST_GAME}/ranking", json={})

    assert response.status_code == 200
    body = response.json()
    assert body["weights"] == [0.2] * 5
    assert body["consistent"] is True
    players = body["players"]
    assert [player["rank"] for player in players] == list(range(1, len(players) + 1))
    closeness = [player["closeness"] for player in players]
    assert closeness == sorted(closeness, reverse=True)
    sent = decisions.calls["topsis"][-1]
    assert sent["benefit"] == [True, False, True, True, True]
    assert len(sent["matrix"]) == len(players)
    # The same request is served from the cache.
    client.post(f"/season/{TEAM}/games/{LAST_GAME}/ranking", json={})
    assert len(decisions.calls["topsis"]) == 1


def test_a_pair_matrix_of_the_wrong_size_is_422(tmp_path: Path, decisions: FakeDecisionsClient) -> None:
    client = make_client(tmp_path, 240, decisions)

    response = client.post(f"/season/{TEAM}/games/{LAST_GAME}/ranking", json={"comparisons": [[1, 2], [0.5, 1]]})

    assert response.status_code == 422
