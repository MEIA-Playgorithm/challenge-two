from collections.abc import Sequence
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ai.decision.evaluation import default_five, default_minutes, equal_minutes, plan_margin
from ai.decision.evaluation_service import EvaluationService
from ai.decision.minutes_problem import meets_limits, objective
from ai.decision.planning import (
    EvaluationPlayer,
    MinutesLimits,
    MinutesPlan,
    MinutesPlayer,
    MinutesResult,
    PlayerMinutes,
)
from ai.decision.routes import evaluation as route
from ai.prediction.prediction import PlayerPrediction
from config import load_minutes_settings
from conftest import CONFIG_FILE
from dependencies import get_evaluation_service

SETTINGS = load_minutes_settings(CONFIG_FILE)
LIMITS = MinutesLimits(
    total=240, min_player=0, max_player=48, min_rotation=5, max_rotation=10, max_tired=28, min_starter=24, step=4
)
PATH = "/season/team/games/game/evaluation"
PRODUCTION = [40, 36, 32, 28, 24, 20, 16, 12, 8, 4]


def make_players(production: Sequence[float]) -> list[EvaluationPlayer]:
    return [
        EvaluationPlayer(f"p{i}", f"Player {i}", "G", value, value, 5.0 * (i + 1)) for i, value in enumerate(production)
    ]


def test_the_default_plan_matches_the_hand_computed_minutes() -> None:
    # Shares of 240 minutes, in steps of 4: 36 (cap), 36, 36, 32, 28, 20, 16, 12, 8, 8 (floor).
    # The sum is 232. The 2 steps go to the best players below the cap: p3 and p4.
    minutes = default_minutes(make_players(PRODUCTION), SETTINGS)

    assert minutes == [36, 36, 36, 36, 32, 20, 16, 12, 8, 8]


def test_the_default_plan_holds_the_total_the_floor_and_the_cap() -> None:
    for production in (
        PRODUCTION,
        [10] * 10,
        [50, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [30, 25, 20, 15, 10, 9, 8, 7, 6, 5, 4, 3],
    ):
        players = make_players(production)
        minutes = default_minutes(players, SETTINGS)
        starters = default_five(players, set())

        assert sum(minutes) == SETTINGS.total
        assert all(minutes[i] >= SETTINGS.min_starter for i in starters)
        assert all(played == 0 or played >= SETTINGS.min_player for played in minutes)
        assert max(minutes) <= SETTINGS.max_player
        assert sum(1 for played in minutes if played > 0) <= SETTINGS.max_rotation


def test_the_default_five_have_the_most_points() -> None:
    players = [EvaluationPlayer(f"p{i}", "n", "G", points, 1.0, None) for i, points in enumerate([5, 9, 7, 1, 8, 6, 2])]

    assert default_five(players, set()) == [1, 4, 2, 5, 0]
    assert default_five(players, {"p1"}) == [4, 2, 5, 0, 6]


def test_the_equal_plan_gives_24_to_each_of_10_players() -> None:
    assert equal_minutes(make_players(PRODUCTION), SETTINGS) == [24] * 10


def test_the_equal_plan_gives_the_leftover_steps_to_the_best_production() -> None:
    minutes = equal_minutes(make_players(PRODUCTION[:9]), SETTINGS)

    # 240 / 9 = 26, rounded down to 24. The 6 leftover steps go to the 6 best players.
    assert minutes == [28] * 6 + [24] * 3
    assert sum(minutes) == SETTINGS.total


def test_the_margin_follows_the_lineup_formula() -> None:
    players = [
        EvaluationPlayer("a", "A", "G", 1, 1, 10.0),
        EvaluationPlayer("b", "B", "G", 1, 1, -5.0),
        EvaluationPlayer("c", "C", "G", 1, 1, None),
    ]
    # The strength term is 2. The 2 players add 1 and -0.25. The player with no value adds 0.
    assert plan_margin(players, [24, 12, 40], 0.6) == pytest.approx(2.0 + 1.0 - 0.25)
    assert plan_margin(players, [0, 0, 0], 0.5) == 0.0


def test_a_player_locked_out_plays_zero() -> None:
    players = make_players(PRODUCTION)

    for minutes in (default_minutes(players, SETTINGS, {"p0"}), equal_minutes(players, SETTINGS, {"p0"})):
        assert minutes[0] == 0
        assert sum(minutes) == SETTINGS.total


def test_the_default_plan_may_break_the_tired_cap() -> None:
    players = make_players(PRODUCTION)
    minutes = default_minutes(players, SETTINGS)
    minutes_players = [
        MinutesPlayer(f"p{i}", float(value), i == 0, "starter" if i < 5 else "free")
        for i, value in enumerate(PRODUCTION)
    ]

    assert minutes[0] > SETTINGS.max_tired
    assert not meets_limits(minutes_players, minutes, SETTINGS)
    assert meets_limits(
        [MinutesPlayer(p.player_id, p.value, False, p.role) for p in minutes_players], minutes, SETTINGS
    )


def fake_service(locks_out: bool = False) -> EvaluationService:
    ids = [f"p{i}" for i in range(12)]
    chosen = [32, 32, 28, 28, 28, 24, 20, 16, 12, 12, 8, 0]
    plan = MinutesPlan(0.0, 0.0, True, tuple(PlayerMinutes(i, m) for i, m in zip(ids, chosen, strict=True)))
    ranked = [
        SimpleNamespace(
            player_id=player_id,
            starter=i < 5,
            closeness=0.5 + i / 40,
            availability=1.0,
            values=(40.0 - 3 * i, 0.1, 2.0),
        )
        for i, player_id in enumerate(ids)
    ]
    players = [
        SimpleNamespace(
            player_id=player_id,
            name=f"Player {i}",
            position="G",
            plus_minus_per_48=float(i),
            prediction=PlayerPrediction(30.0 - 2 * i, 4.0, 3.0, "model"),
        )
        for i, player_id in enumerate(ids)
    ]
    return EvaluationService(
        SETTINGS,
        MagicMock(minutes=lambda *_: MinutesResult(None, plan, LIMITS)),
        MagicMock(ranking=lambda *_: SimpleNamespace(lock_error=None, players=ranked)),
        MagicMock(players=lambda *_: SimpleNamespace(players=players)),
        MagicMock(win_chance=lambda *_: SimpleNamespace(win_probability=0.7)),
    )


def test_the_service_scores_the_3_plans() -> None:
    result = fake_service().evaluation("team", "game", [], {})

    assert result.error is None
    assert [plan.plan for plan in result.plans] == ["chosen", "default", "equal"]
    assert len(result.players) == 12
    by_name = {plan.plan: plan for plan in result.plans}
    assert by_name["chosen"].starters == ("p0", "p1", "p2", "p3", "p4")
    assert by_name["equal"].limits_met
    for plan in result.plans:
        assert sum(item.minutes for item in plan.minutes) == SETTINGS.total
        minutes_players = [MinutesPlayer(f"p{i}", (40.0 - 3 * i) * (0.5 + i / 40), False, "free") for i in range(12)]
        assert plan.objective == pytest.approx(objective(minutes_players, [item.minutes for item in plan.minutes]))
    expected_margin = (0.7 - 0.5) * 20 + sum(
        i / 5 * item.minutes / 48 for i, item in enumerate(by_name["chosen"].minutes)
    )
    assert by_name["chosen"].margin == pytest.approx(expected_margin)
    feasible = [plan for plan in result.plans if plan.limits_met]
    assert result.best_objective == max(feasible, key=lambda plan: plan.objective).plan
    assert result.best_margin == max(feasible, key=lambda plan: plan.margin).plan


def test_the_out_lock_gives_zero_minutes_in_every_plan() -> None:
    result = fake_service().evaluation("team", "game", [], {"p0": "out"})

    for name in ("default", "equal"):
        minutes = {
            item.player_id: item.minutes for item in next(plan for plan in result.plans if plan.plan == name).minutes
        }
        assert minutes["p0"] == 0


def test_a_lock_error_gives_no_plans() -> None:
    service = fake_service()
    service._ranking_service = MagicMock(ranking=lambda *_: SimpleNamespace(lock_error="Too many locks."))
    result = service.evaluation("team", "game", [], {})

    assert result.lock_error == "Too many locks."
    assert result.plans == ()
    assert result.best_objective is None


def test_the_evaluation_route_has_the_contract_fields() -> None:
    app = FastAPI()
    service = fake_service()
    app.dependency_overrides[get_evaluation_service] = lambda: service
    app.include_router(route.router)
    response = TestClient(app).post(PATH, json={"comparisons": [], "locks": {}})

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"lock_error", "error", "win_chance", "plans", "players", "best_objective", "best_margin"}
    assert body["win_chance"] == 0.7
    assert set(body["plans"][0]) == {"plan", "label", "starters", "minutes", "objective", "margin", "limits_met"}
    assert set(body["players"][0]) == {"player_id", "name", "position", "points", "production", "plus_minus_per_48"}
    assert body["plans"][0]["minutes"][0] == {"player_id": "p0", "minutes": 32}


def build_service(
    count: int = 12, tired: int | None = None, minutes_result=None, ranking_error: str | None = None
) -> EvaluationService:
    """A service on fake data. The player tired has no rest days."""
    ids = [f"p{i}" for i in range(count)]
    chosen = [20] * 12 if count >= 12 else [30] * count
    plan = MinutesPlan(0.0, 0.0, True, tuple(PlayerMinutes(i, m) for i, m in zip(ids, chosen[:count], strict=True)))
    result = minutes_result or (lambda: MinutesResult(None, plan, LIMITS))
    ranked = [
        SimpleNamespace(
            player_id=player_id,
            starter=i < 5,
            closeness=0.5,
            availability=1.0,
            values=(40.0 - 3 * i, 0.1, 0.0 if i == tired else 2.0),
        )
        for i, player_id in enumerate(ids)
    ]
    players = [
        SimpleNamespace(
            player_id=player_id,
            name=f"Player {i}",
            position="G",
            plus_minus_per_48=1.0,
            prediction=PlayerPrediction(30.0 - 2 * i, 4.0, 3.0, "model"),
        )
        for i, player_id in enumerate(ids)
    ]
    return EvaluationService(
        SETTINGS,
        MagicMock(minutes=lambda *_: result()),
        MagicMock(ranking=lambda *_: SimpleNamespace(lock_error=ranking_error, players=ranked)),
        MagicMock(players=lambda *_: SimpleNamespace(players=players)),
        MagicMock(win_chance=lambda *_: SimpleNamespace(win_probability=0.5)),
    )


def test_an_infeasible_minutes_plan_gives_error_not_lock_error() -> None:
    message = "No minutes plan meets the limits: only 3 players can play."
    service = build_service(minutes_result=lambda: MinutesResult(message, None, LIMITS))
    result = service.evaluation("team", "game", [], {})

    assert result.error == message
    assert result.lock_error is None
    assert result.plans == ()


def test_a_ranking_lock_error_gives_lock_error_not_error() -> None:
    result = build_service(ranking_error="Too many locks.").evaluation("team", "game", [], {})

    assert result.lock_error == "Too many locks."
    assert result.error is None
    assert result.plans == ()


def test_no_best_plan_when_no_plan_meets_the_limits() -> None:
    # 8 players who are all tired play at most 28 minutes, so no plan of 240 minutes can meet the limits.
    service = build_service(count=8)
    service._ranking_service = MagicMock(
        ranking=lambda *_: SimpleNamespace(
            lock_error=None,
            players=[
                SimpleNamespace(
                    player_id=f"p{i}", starter=i < 5, closeness=0.5, availability=1.0, values=(10.0, 0.1, 0.0)
                )
                for i in range(8)
            ],
        )
    )
    result = service.evaluation("team", "game", [], {})

    assert [plan.limits_met for plan in result.plans] == [False, False, False]
    assert result.best_objective is None
    assert result.best_margin is None


def test_the_equal_plan_breaks_the_limit_of_a_tired_player() -> None:
    result = build_service(count=8, tired=0).evaluation("team", "game", [], {})
    equal = next(plan for plan in result.plans if plan.plan == "equal")

    # 240 / 8 = 30, rounded down to 28. The 4 leftover steps go to the best 4, and the tired player is the best.
    assert equal.minutes[0].minutes == 32 > SETTINGS.max_tired
    assert not equal.limits_met


def test_the_equal_plan_of_9_players_has_6_at_28_and_3_at_24() -> None:
    result = build_service(count=9).evaluation("team", "game", [], {})
    equal = next(plan for plan in result.plans if plan.plan == "equal")
    played = sorted((item.minutes for item in equal.minutes), reverse=True)

    assert played == [28] * 6 + [24] * 3


def test_all_players_out_give_a_valid_response() -> None:
    out = {f"p{i}": "out" for i in range(12)}
    result = build_service().evaluation("team", "game", [], out)

    assert result.error is None
    for name in ("default", "equal"):
        plan = next(plan for plan in result.plans if plan.plan == name)
        assert all(item.minutes == 0 for item in plan.minutes)
        assert plan.starters == ()
        assert not plan.limits_met
    assert result.best_objective is None


def test_the_cache_returns_the_same_object() -> None:
    service = build_service()
    first = service.evaluation("team", "game", [], {})

    assert service.evaluation("team", "game", [], {}) is first
    assert service.evaluation("team", "game", [], {"p0": "out"}) is not first
