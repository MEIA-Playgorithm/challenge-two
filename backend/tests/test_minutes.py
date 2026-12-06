import random
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai.decision.minutes_linear_programming import build_minutes_problem, read_minutes, solve_linear_programming
from ai.decision.planning import MinutesPlayer
from config import load_minutes_settings
from conftest import (
    CONFIG_FILE,
    FakeDecisionsClient,
    copy_fixture_with_absences,
    fixture_config_text,
    make_settings,
    trained_client,
)

TEAM = "1610612738"
LAST_GAME = "0022300048"
SETTINGS = load_minutes_settings(CONFIG_FILE)


def make_players(count: int, seed: int, outs: int = 0, tired: int = 0, starters: int = 0) -> list[MinutesPlayer]:
    rng = random.Random(seed)
    roles = ["out"] * outs + ["starter"] * starters + ["free"] * (count - outs - starters)
    flags = [True] * tired + [False] * (count - tired)
    rng.shuffle(roles)
    rng.shuffle(flags)
    return [MinutesPlayer(f"p{i}", round(rng.uniform(1, 30), 3), flags[i], roles[i]) for i in range(count)]


def test_the_problem_has_a_variable_for_each_player_and_allowed_minute() -> None:
    players = [
        MinutesPlayer("free", 2.0, False, "free"),
        MinutesPlayer("tired", 1.0, True, "free"),
        MinutesPlayer("starter", 3.0, False, "starter"),
        MinutesPlayer("out", 5.0, False, "out"),
    ]

    problem = build_minutes_problem(players, SETTINGS)

    assert problem is not None
    names = problem["variables"]
    minutes_of = {p: [int(n.split("_")[2]) for n in names if n.split("_")[1] == str(p)] for p in range(4)}
    # A free player plays 8 to 36 minutes, a tired player 8 to 28, a starter 20 to 36 and a player who is out no minutes.
    assert minutes_of[0] == list(range(8, 37, 4))
    assert minutes_of[1] == list(range(8, 29, 4))
    assert minutes_of[2] == list(range(20, 37, 4))
    assert minutes_of[3] == []
    assert problem["maximize"]["minutes_0_8"] == pytest.approx(16.0)
    assert problem["maximize"]["minutes_2_36"] == pytest.approx(108.0)


def test_each_player_takes_one_value_and_a_starter_exactly_one() -> None:
    players = [MinutesPlayer("a", 2.0, False, "free"), MinutesPlayer("b", 3.0, False, "starter")]

    problem = build_minutes_problem(players, SETTINGS)

    assert problem is not None
    constraints = problem["constraints"]
    assert constraints[0] == {"terms": {f"minutes_0_{k}": 1 for k in range(8, 37, 4)}, "upper": 1}
    assert constraints[1] == {"terms": {f"minutes_1_{k}": 1 for k in range(20, 37, 4)}, "lower": 1, "upper": 1}


def test_the_minutes_add_up_to_the_total_and_the_rotation_has_limits() -> None:
    players = make_players(9, 1, outs=1)

    problem = build_minutes_problem(players, SETTINGS)

    assert problem is not None
    # 8 players with a value. 1 constraint for each of them, then the total, then the rotation.
    assert len(problem["constraints"]) == 8 + 2
    total, rotation = problem["constraints"][-2:]
    assert total["lower"] == total["upper"] == SETTINGS.total
    assert total["terms"] == {name: int(name.split("_")[2]) for name in problem["variables"]}
    assert (rotation["lower"], rotation["upper"]) == (SETTINGS.min_rotation, SETTINGS.max_rotation)
    assert set(rotation["terms"].values()) == {1}
    assert set(rotation["terms"]) == set(problem["variables"])


def test_a_problem_with_nobody_to_play_has_no_solution() -> None:
    decisions = FakeDecisionsClient()
    players = make_players(8, 1, outs=8)

    assert build_minutes_problem(players, SETTINGS) is None
    assert solve_linear_programming(decisions, players, SETTINGS) is None
    assert "minutes" not in decisions.requests


def test_a_starter_with_no_allowed_minutes_has_no_solution() -> None:
    # The floor of a starter is above the cap of a tired player.
    settings = replace(SETTINGS, min_starter=32)
    players = [MinutesPlayer("a", 1.0, True, "starter"), *make_players(8, 1)]

    assert build_minutes_problem(players, settings) is None


def test_the_minutes_are_read_from_the_values() -> None:
    players = make_players(4, 1)

    assert read_minutes(players, {"minutes_0_20": 1, "minutes_1_8": 0, "minutes_3_36": 1}) == [20, 0, 0, 36]


def test_the_solver_answer_gives_the_minutes_and_the_time() -> None:
    decisions = FakeDecisionsClient()
    decisions.answers["minutes"] = lambda request: {name: int(name.endswith("_20")) for name in request["variables"]}
    players = make_players(6, 1)

    assert solve_linear_programming(decisions, players, SETTINGS) == ([20] * 6, 0.002)


def test_an_infeasible_answer_gives_no_minutes() -> None:
    decisions = FakeDecisionsClient()

    assert solve_linear_programming(decisions, make_players(8, 1), SETTINGS) is None
    assert len(decisions.requests["minutes"]) == 1


def equal_minutes(request: dict) -> dict[str, int]:
    """Answer the minutes problem: every player with a value plays the same minutes."""
    players = {name.split("_")[1] for name in request["variables"]}
    total = request["constraints"][-2]["lower"]
    return {name: int(int(name.split("_")[2]) == total // len(players)) for name in request["variables"]}


def make_client(tmp_path: Path, total: int, decisions: FakeDecisionsClient | None = None) -> TestClient:
    # The fixture team has 6 players and they all had no rest day, so each one is tired.
    # min_rotation is 5 in the ranking and in decision.minutes, because the replace changes every match.
    config = tmp_path / "config.yaml"
    text = fixture_config_text().replace("total: 240", f"total: {total}")
    config.write_text(text.replace("min_rotation: 8", "min_rotation: 5"))
    return trained_client(make_settings(copy_fixture_with_absences(tmp_path), config), decisions)


@pytest.fixture
def decisions() -> FakeDecisionsClient:
    fake = FakeDecisionsClient()
    fake.answers["minutes"] = equal_minutes
    return fake


@pytest.fixture
def season_client(tmp_path: Path, decisions: FakeDecisionsClient) -> TestClient:
    return make_client(tmp_path, 120, decisions)


def minutes_request(client: TestClient, locks: dict[str, str] | None = None) -> dict:
    comparisons = client.get("/planning/criteria").json()["presets"][0]["comparisons"]
    return {"comparisons": comparisons, "locks": locks or {}}


def test_the_minutes_route(season_client: TestClient, decisions: FakeDecisionsClient) -> None:
    path = f"/season/{TEAM}/games/{LAST_GAME}/minutes"
    request = minutes_request(season_client)
    response = season_client.post(path, json=request)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"lock_error", "plan", "limits"}
    assert body["lock_error"] is None
    assert body["limits"]["total"] == 120
    assert body["limits"]["min_rotation"] == 5
    ranked = season_client.post(f"/season/{TEAM}/games/{LAST_GAME}/ranking", json=request).json()["players"]
    plan = body["plan"]
    assert set(plan) == {"objective", "seconds", "limits_met", "minutes"}
    assert plan["limits_met"]
    assert plan["seconds"] == 0.002
    assert [item["player_id"] for item in plan["minutes"]] == [player["player_id"] for player in ranked]
    assert [item["minutes"] for item in plan["minutes"]] == [20] * 6
    assert plan["objective"] == pytest.approx(
        sum(p["values"][0] * p["closeness"] * p["availability"] * 20 for p in ranked)
    )
    # The same request is cached.
    assert season_client.post(path, json=request).json() == body
    assert len(decisions.requests["minutes"]) == 1


def test_the_minutes_route_sends_the_rules_of_the_config(
    season_client: TestClient, decisions: FakeDecisionsClient
) -> None:
    request = minutes_request(season_client)
    season_client.post(f"/season/{TEAM}/games/{LAST_GAME}/minutes", json=request)

    sent = decisions.requests["minutes"][0]
    total, rotation = sent["constraints"][-2:]
    assert total["lower"] == total["upper"] == 120
    assert (rotation["lower"], rotation["upper"]) == (5, 10)
    # The 6 players are tired: no value above 28 minutes. The 5 starters play at least 20.
    assert max(int(name.split("_")[2]) for name in sent["variables"]) == 28
    assert sum("lower" in constraint and constraint["lower"] == 1 for constraint in sent["constraints"][:-2]) == 5


def test_a_lock_out_leaves_the_player_without_variables(
    season_client: TestClient, decisions: FakeDecisionsClient
) -> None:
    request = minutes_request(season_client)
    ranked = season_client.post(f"/season/{TEAM}/games/{LAST_GAME}/ranking", json=request).json()["players"]
    out = ranked[-1]["player_id"]

    body = season_client.post(
        f"/season/{TEAM}/games/{LAST_GAME}/minutes", json=minutes_request(season_client, {out: "out"})
    ).json()

    sent = decisions.requests["minutes"][0]
    assert len({name.split("_")[1] for name in sent["variables"]}) == 5
    assert next(item for item in body["plan"]["minutes"] if item["player_id"] == out)["minutes"] == 0


def test_the_minutes_route_with_no_feasible_plan_gives_a_lock_error(tmp_path: Path) -> None:
    client = make_client(tmp_path, 240)
    request = minutes_request(client)
    ranked = client.post(f"/season/{TEAM}/games/{LAST_GAME}/ranking", json=request).json()["players"]
    path = f"/season/{TEAM}/games/{LAST_GAME}/minutes"

    # The decisions service says that the problem has no solution. The ranking passes.
    response = client.post(path, json=request)

    assert response.status_code == 200
    body = response.json()
    assert body["plan"] is None
    assert "only 6 players can play, 6 are tired (cap 28 minutes)" in body["lock_error"]
    assert body["limits"]["step"] == 4
    # Everyone out: the ranking itself gives the lock error.
    everyone = {player["player_id"]: "out" for player in ranked}
    out = client.post(path, json={**request, "locks": everyone}).json()
    assert out["plan"] is None
    assert out["lock_error"]


def test_the_minutes_route_errors(season_client: TestClient) -> None:
    body = minutes_request(season_client)

    assert season_client.post(f"/season/{TEAM}/games/missing/minutes", json=body).status_code == 404
    assert (
        season_client.post(f"/season/{TEAM}/games/{LAST_GAME}/minutes", json={**body, "locks": {"1": "x"}}).status_code
        == 422
    )
