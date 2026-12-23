from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai.decision.effort_states import (
    END,
    allowed_plans,
    effort_states,
    forward_pass,
    most_effort,
    state_name,
)
from ai.decision.next_games_service import resting_players
from config import load_next_games_settings
from conftest import CONFIG_FILE, FakeDecisionsClient
from test_plan import TEAM, game_player, make_client

SETTINGS = load_next_games_settings(CONFIG_FILE)
EFFORTS = list(SETTINGS.efforts)
# The same chances in each game: more effort wins more often.
CHANCES = [{"light": 0.3, "normal": 0.5, "push": 0.7}] * 3
# The team plays on 2 days in a row before the second game of the fixture plan.
FIRST_GAME = "0022300045"
# The only player of the fixture team who is 33 or older.
VETERAN = "384"


def minutes_of(plan: tuple[str, ...]) -> list[int]:
    return [SETTINGS.efforts[effort] for effort in plan]


def test_the_efforts_respect_the_budget_and_the_back_to_back_rule() -> None:
    plans = allowed_plans([EFFORTS] * 3, [False, True, False], SETTINGS)

    assert all(sum(minutes_of(plan)) <= 96 and sum(minutes_of(plan)[:2]) <= 64 for plan in plans)
    assert ("light", "push", "normal") in plans
    assert ("push", "push", "light") not in plans
    assert ("normal", "push", "light") not in plans
    assert ("push", "push", "push") not in plans
    # With 1 game left there is no limit.
    assert allowed_plans([EFFORTS], [True], SETTINGS) == [("light",), ("normal",), ("push",)]


def test_the_most_effort_goes_to_the_games_in_the_order() -> None:
    plans = allowed_plans([EFFORTS] * 3, [False] * 3, SETTINGS)

    assert most_effort(plans, [0, 1, 2], SETTINGS) == ("push", "normal", "light")
    assert most_effort(plans, [2, 0, 1], SETTINGS) == ("normal", "light", "push")


def solve(target: int) -> dict[str, str]:
    plans = allowed_plans([EFFORTS] * 3, [False] * 3, SETTINGS)
    states = effort_states(plans, CHANCES, target, SETTINGS)
    return FakeDecisionsClient().mdp(state_name(0, 0, 96, ""), states)["policy"]


def test_the_policy_changes_with_the_wins() -> None:
    policy = solve(target=2)

    # The last game after a light and a normal effort has 36 minutes left.
    assert policy[state_name(2, 1, 36, "normal")] == "push"
    # The goal is already reached, or cannot be reached: the policy asks for no more than light.
    assert policy[state_name(2, 2, 36, "normal")] == "light"
    assert policy[state_name(2, 0, 36, "normal")] == "light"
    assert policy[state_name(3, 2, 0, "push")] == END


def test_the_forward_pass_follows_every_result() -> None:
    decisions, totals = forward_pass(lambda *_: "normal", CHANCES, SETTINGS)

    assert totals == pytest.approx({0: 0.125, 1: 0.375, 2: 0.375, 3: 0.125})
    assert decisions[(1, 1, "normal")] == pytest.approx(0.5)


def test_only_an_available_load_managed_player_with_many_minutes_is_resting() -> None:
    players = [
        game_player(player_id="star", minutes=30.0),
        game_player(player_id="bench", minutes=14.0),
        game_player(player_id="out", minutes=30.0, availability=0.0),
        game_player(player_id="young", minutes=30.0),
    ]

    assert resting_players(players, ["star", "bench", "out"]) == ("star",)


@pytest.fixture
def season_client(tmp_path: Path) -> TestClient:
    return make_client(tmp_path)


def horizon_path(game: str = FIRST_GAME) -> str:
    return f"/season/{TEAM}/games/{game}/horizon"


def test_the_horizon_route(season_client: TestClient) -> None:
    body = season_client.post(horizon_path(), json={"games": 5, "target": 1}).json()

    # The season has 2 games left.
    games = body["games"]
    assert [game["back_to_back"] for game in games] == [False, True]
    assert all(set(game["effort_chances"]) == set(EFFORTS) for game in games)
    assert (body["budget"], body["back_to_back_budget"], body["target"]) == (64, 64, 1)
    assert body["states"] > 0

    assert [strategy["name"] for strategy in body["strategies"]] == ["mdp", "closest_game", "game_by_game"]
    for strategy in body["strategies"]:
        efforts = [game["effort"] for game in strategy["games"]]
        assert sum(SETTINGS.efforts[effort] for effort in efforts) <= 64
    mdp, *others = body["strategies"]
    assert all(mdp["target_probability"] >= other["target_probability"] - 1e-9 for other in others)
    assert {step["game_id"] for step in mdp["policy"]} == {game["game_id"] for game in games}
    assert all(other["policy"] == [] for other in others)

    # The veteran plays the first game and rests in the second game of the back-to-back.
    reasons = {player["player_id"]: player["load_managed"] for player in body["players"]}
    assert reasons[VETERAN] == "age 33"
    first, second = mdp["games"]
    # He has less than 20 predicted minutes, so the answer does not list him as resting.
    assert first["resting"] == second["resting"] == []
    assert VETERAN not in [item["player_id"] for item in second["minutes"]]


def test_a_locked_veteran_still_rests_in_the_back_to_back(season_client: TestClient) -> None:
    body = season_client.post(horizon_path(), json={"games": 2, "target": 1, "locks": {VETERAN: "starter"}}).json()

    first, second = body["strategies"][0]["games"]
    assert VETERAN in [item["player_id"] for item in first["minutes"]]
    assert VETERAN not in [item["player_id"] for item in second["minutes"]]


def test_a_lock_on_the_first_game_wins_over_load_management(season_client: TestClient) -> None:
    second_night = season_client.post(horizon_path(), json={"games": 2, "target": 1}).json()["games"][1]["game_id"]
    body = season_client.post(
        horizon_path(second_night), json={"games": 1, "target": 1, "locks": {VETERAN: "starter"}}
    ).json()

    assert body["games"][0]["back_to_back"] is True
    assert VETERAN in [item["player_id"] for item in body["strategies"][0]["games"][0]["minutes"]]


def test_the_horizon_route_errors(season_client: TestClient) -> None:
    above = season_client.post(horizon_path(), json={"games": 5, "target": 3})
    assert above.status_code == 422
    assert "holds 2 games" in above.json()["detail"]
    assert season_client.post(horizon_path(), json={"games": 6, "target": 1}).status_code == 422
    assert season_client.post(horizon_path(), json={"games": 2, "target": 0}).status_code == 422
    assert season_client.post(horizon_path("missing"), json={"games": 2, "target": 1}).status_code == 404
    no_plan = season_client.post(horizon_path(), json={"games": 2, "target": 1, "locks": {"x": "starter"}})
    assert no_plan.status_code == 422
    assert "no possible plan" in no_plan.json()["detail"]
