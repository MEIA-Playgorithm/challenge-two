from dataclasses import replace
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ai.decision import effort_plans
from ai.decision.effort_states import (
    END,
    allowed_plans,
    effort_states,
    forward_pass,
    most_effort,
    state_name,
)
from ai.decision.next_games import HorizonGame, HorizonPlan, HorizonRequest
from ai.decision.next_games_service import load_managed_players, resting_players
from ai.decision.plan_score_service import PlanChange
from ai.decision.planning import PlanRequest, PlayerMinutes
from ai.evaluation.what_ifs import same_effort
from ai.prediction.prediction import GamePlayers
from config import load_next_games_settings
from conftest import CONFIG_FILE, FakeDecisionsClient
from errors import InvalidDataError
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


def test_the_youngest_veteran_plays_when_too_few_players_are_left() -> None:
    players = [
        game_player(player_id="oldest", age=38.0),
        game_player(player_id="veteran", age=34.0),
        game_player(player_id="injured", age=35.0, availability=0.0),
        *(game_player(player_id=f"young{i}", age=25.0) for i in range(3)),
    ]

    assert load_managed_players(players, 33, 3) == ["oldest", "injured", "veteran"]
    assert load_managed_players(players, 33, 4) == ["oldest", "injured"]
    assert load_managed_players(players, 33, 5) == ["injured"]
    assert load_managed_players(players, 33, 9) == ["injured"]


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
        # So no player passes the shared limit over the games.
        played = [item for game in strategy["games"] for item in game["minutes"]]
        for player_id in {item["player_id"] for item in played}:
            assert sum(item["minutes"] for item in played if item["player_id"] == player_id) <= body["budget"]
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
    assert body["caps"][VETERAN] > 0


def test_the_caps_keep_every_resting_player_out(season_client: TestClient) -> None:
    first_night = season_client.post(horizon_path(), json={"games": 2, "target": 1}).json()
    second_game = first_night["games"][1]["game_id"]
    # Without the veteran only 4 players are available, so the coach also starts the one on the injury report.
    players = season_client.get(f"/season/{TEAM}/games/{second_game}/players").json()["players"]
    locks = {
        player["player_id"]: "starter" for player in players if player["prediction"] and not player["availability"]
    }
    second_night = season_client.post(horizon_path(second_game), json={"games": 1, "target": 1, "locks": locks}).json()

    effort = first_night["strategies"][0]["games"][0]["effort"]
    assert set(first_night["caps"].values()) == {SETTINGS.efforts[effort]}
    # The veteran has less than 20 predicted minutes: the answer does not list him as resting, but he has no minutes.
    assert second_night["strategies"][0]["games"][0]["resting"] == []
    assert second_night["caps"][VETERAN] == 0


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


def test_the_error_of_a_game_with_no_plan_gives_its_own_reason() -> None:
    def plan_with(_players: GamePlayers, request: PlanRequest) -> Any:
        # The locks tell the 2 games apart. The first game has no plan either, but only for 1 effort.
        first = "first" in request.locks
        light = request.caps["a"] == min(SETTINGS.efforts.values())
        error = ("first game" if light else None) if first else "second game"
        plan = None if error else SimpleNamespace(minutes=(PlayerMinutes("a", 240),))
        return SimpleNamespace(lock_error=error, plan=plan)

    player: Any = SimpleNamespace(player_id="a", days_since_last_game=None, value_per_minute=1.0, minutes=30.0)
    players = GamePlayers("g", "t", date(2026, 1, 1), "ridge", {}, None, [player])
    service: Any = SimpleNamespace(plan_with=plan_with)
    request = HorizonRequest(games=2, target=1, locks={"first": "out"})
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(effort_plans, "plan_change", lambda _players, result: PlanChange(0.0) if result.plan else None)
        with pytest.raises(InvalidDataError, match=r"Game 2 .* has no possible plan\. second game"):
            effort_plans.plan_efforts(service, SETTINGS, players, [False, True], [[], []], request)


def test_the_same_effort_needs_an_effort_with_a_plan_in_every_game() -> None:
    def game(chances: dict[str, float | None]) -> HorizonGame:
        return HorizonGame("g", date(2026, 1, 1), "o", True, False, 0.5, chances, 0.0)

    plan = HorizonPlan((game({"light": 0.4}), game({"light": 0.5})), (), 64, 64, 2, (), {}, 0)
    assert same_effort(plan, SETTINGS) == pytest.approx(0.2)
    assert (
        same_effort(replace(plan, games=(game({"light": 0.4, "push": None}), game({"light": None}))), SETTINGS) is None
    )
