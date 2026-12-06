from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai.decision.ranking_service import CRITERIA
from ai.decision.starters import choose_starters, lock_problem
from conftest import (
    FakeDecisionsClient,
    copy_fixture_with_absences,
    fixture_config_text,
    make_settings,
    trained_client,
)
from errors import InvalidDataError

TEAM = "1610612738"
LAST_GAME = "0022300048"


@pytest.fixture
def decisions() -> FakeDecisionsClient:
    return FakeDecisionsClient()


@pytest.fixture
def season_client(tmp_path: Path, decisions: FakeDecisionsClient) -> TestClient:
    config = tmp_path / "config.yaml"
    text = fixture_config_text()
    config.write_text(text.replace("min_rotation: 8", "min_rotation: 5"))
    return trained_client(make_settings(copy_fixture_with_absences(tmp_path), config), decisions)


def ordered_players() -> list[tuple[str, str]]:
    return [
        ("g1", "G"),
        ("g2", "G"),
        ("g3", "G"),
        ("f1", "F"),
        ("f2", "F"),
        ("f3", "F"),
        ("c1", "C"),
        ("c2", "C"),
    ]


def test_starters_are_2_guards_2_forwards_and_1_center() -> None:
    assert choose_starters(ordered_players(), {}) == {"g1", "g2", "f1", "f2", "c1"}


def test_locks_start_or_bench_players() -> None:
    locks = {"g1": "out", "g3": "starter", "c1": "out"}

    assert choose_starters(ordered_players(), locks) == {"g2", "g3", "f1", "f2", "c2"}


def test_a_slot_without_a_player_at_its_position_takes_the_best_remaining() -> None:
    ordered = [("g1", "G"), ("g2", "G"), ("g3", "G"), ("f1", "F"), ("f2", "F"), ("f3", "F")]

    assert choose_starters(ordered, {}) == {"g1", "g2", "f1", "f2", "g3"}


def test_lock_problems() -> None:
    ordered = ordered_players()

    assert lock_problem(ordered, {}, 8) is None
    assert lock_problem(ordered, dict.fromkeys(["g1", "g2", "g3"], "starter"), 8) is None
    too_many = dict.fromkeys(["g1", "g2", "f1", "f2", "c1", "c2"], "starter")
    too_many_problem = lock_problem(ordered, too_many, 8)
    too_few_problem = lock_problem(ordered, {"g1": "out"}, 8)
    assert too_many_problem is not None
    assert too_few_problem is not None
    assert "Too many starters locked:" in too_many_problem
    assert "Only 7 players" in too_few_problem


def test_the_criteria_route(season_client: TestClient) -> None:
    response = season_client.get("/planning/criteria")

    assert response.status_code == 200, response.text
    body = response.json()
    assert [c["key"] for c in body["criteria"]] == [c.key for c in CRITERIA]
    assert set(body["criteria"][0]) == {"key", "label", "hint", "benefit"}
    assert [p["name"] for p in body["presets"]] == ["Win now", "Rest stars", "Develop young"]
    for preset in body["presets"]:
        assert sum(preset["weights"]) == pytest.approx(1.0)
        assert preset["consistency_ratio"] < 0.1
    assert "correlations" not in body


def test_the_correlations_route(season_client: TestClient) -> None:
    response = season_client.get("/planning/correlations")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["checked"] == [c.key for c in CRITERIA] + ["availability"]
    assert body["games"] > 0
    assert len(body["correlations"]) == 15
    assert {(pair["a"], pair["b"]) for pair in body["correlations"]} >= {("fatigue", "availability")}
    assert all(-1.0 <= pair["r"] <= 1.0 for pair in body["correlations"])
    assert season_client.get("/planning/correlations").json() == body


def test_the_ranking_route(season_client: TestClient) -> None:
    comparisons = season_client.get("/planning/criteria").json()["presets"][0]["comparisons"]
    path = f"/season/{TEAM}/games/{LAST_GAME}/ranking"

    response = season_client.post(path, json={"comparisons": comparisons, "locks": {}})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["consistent"] is True
    assert body["lock_error"] is None
    players = body["players"]
    assert [p["rank"] for p in players] == list(range(1, len(players) + 1))
    closeness = [p["closeness"] for p in players]
    assert closeness == sorted(closeness, reverse=True)
    assert all(len(p["values"]) == 5 for p in players)
    assert sum(p["starter"] for p in players) == min(5, len(players))

    out = [players[0]["player_id"], players[1]["player_id"]]
    one_out = season_client.post(path, json={"comparisons": comparisons, "locks": {out[0]: "out"}}).json()
    assert one_out["lock_error"] is None
    assert next(p for p in one_out["players"] if p["player_id"] == out[0])["starter"] is False
    locked = season_client.post(path, json={"comparisons": comparisons, "locks": dict.fromkeys(out, "out")}).json()
    assert locked["lock_error"] is not None
    assert not any(p["starter"] for p in locked["players"])


def test_the_ranking_route_errors(season_client: TestClient) -> None:
    comparisons = season_client.get("/planning/criteria").json()["presets"][0]["comparisons"]
    body = {"comparisons": comparisons, "locks": {}}

    assert season_client.post(f"/season/{TEAM}/games/missing/ranking", json=body).status_code == 404
    path = f"/season/{TEAM}/games/{LAST_GAME}/ranking"
    assert season_client.post(path, json={"comparisons": [[1]], "locks": {}}).status_code == 422
    assert season_client.post(path, json={"comparisons": comparisons, "locks": {"1": "bench"}}).status_code == 422


def test_the_ranking_route_gives_the_starting_five(season_client: TestClient) -> None:
    comparisons = season_client.get("/planning/criteria").json()["presets"][0]["comparisons"]
    path = f"/season/{TEAM}/games/{LAST_GAME}/ranking"

    body = season_client.post(path, json={"comparisons": comparisons, "locks": {}}).json()

    players = body["players"]
    starting = body["starting"]
    if body["lock_error"] is None:
        assert starting["objective"] > 0
        assert starting["off_position_fit"] == 0.8
        assert starting["availability_threshold"] == 0.5
        assert sorted(p["slot"] for p in players if p["starter"]) == ["C", "F", "F", "G", "G"]
    else:
        assert starting is None
    for player in players:
        assert player["starter"] == (player["slot"] is not None)
        assert player["off_position"] == (player["slot"] is not None and player["slot"] != player["position"])
        assert 0.0 <= player["availability"] <= 1.0
        assert player["can_start"] == (player["availability"] >= 0.5)
        if player["starter"]:
            assert player["can_start"]

    out = dict.fromkeys([players[0]["player_id"], players[1]["player_id"]], "out")
    failed = season_client.post(path, json={"comparisons": comparisons, "locks": out}).json()
    assert failed["starting"] is None
    assert failed["lock_error"] is not None
    assert all(p["slot"] is None and not p["off_position"] for p in failed["players"])
    assert not any(p["can_start"] for p in failed["players"] if p["player_id"] in out)


def test_a_locked_starter_without_a_prediction_is_a_lock_error(season_client: TestClient) -> None:
    comparisons = season_client.get("/planning/criteria").json()["presets"][0]["comparisons"]
    path = f"/season/{TEAM}/games/{LAST_GAME}/ranking"

    starter = season_client.post(path, json={"comparisons": comparisons, "locks": {"nobody": "starter"}}).json()
    out = season_client.post(path, json={"comparisons": comparisons, "locks": {"nobody": "out"}}).json()

    assert starter["lock_error"] == "Player nobody is locked but has no prediction for this game."
    assert starter["starting"] is None
    assert out["lock_error"] is None


def test_the_ranking_sends_the_criteria_to_the_decisions_service(
    season_client: TestClient, decisions: FakeDecisionsClient
) -> None:
    comparisons = season_client.get("/planning/criteria").json()["presets"][0]["comparisons"]
    path = f"/season/{TEAM}/games/{LAST_GAME}/ranking"

    body = season_client.post(path, json={"comparisons": comparisons, "locks": {}}).json()

    assert decisions.requests["ahp"][-1] == {"comparisons": comparisons}
    sent = decisions.requests["topsis"][0]
    assert len(sent["matrix"]) == len(body["players"])
    assert all(len(row) == 5 for row in sent["matrix"])
    assert sent["weights"] == body["weights"] == [0.2] * 5
    assert sent["benefit"] == [c.benefit for c in CRITERIA]
    assert sent["benefit"] == [True, False, True, True, True]
    assert len(decisions.requests["start"]) == 1


def test_a_matrix_that_the_decisions_service_rejects_is_a_422(
    season_client: TestClient, decisions: FakeDecisionsClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def reject(_comparisons: list[list[float]]) -> dict:
        raise InvalidDataError("The pair matrix must be reciprocal.")

    monkeypatch.setattr(decisions, "ahp", reject)
    comparisons = [[1.0] * 5 for _ in range(5)]

    response = season_client.post(
        f"/season/{TEAM}/games/{LAST_GAME}/ranking", json={"comparisons": comparisons, "locks": {}}
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "The pair matrix must be reciprocal."}
