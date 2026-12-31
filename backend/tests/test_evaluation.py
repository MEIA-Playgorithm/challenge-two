import math
from dataclasses import replace
from datetime import date
from itertools import product
from pathlib import Path
from random import Random
from types import SimpleNamespace
from typing import Any

import numpy as np
from fastapi.testclient import TestClient

from ai.decision.substitution_mdp_service import QuarterProblem
from ai.decision.substitution_states import START, quarter_states, state_name
from ai.evaluation.decision_backtest import GameTrial, check_priors, compare_orders, compare_plans, score_search
from ai.evaluation.evaluation import (
    CloseGames,
    Difference,
    Evaluation,
    GoalComparison,
    MarginGroup,
    OrderComparison,
    PlanBacktest,
    PolicyComparison,
    SearchQuality,
    Sensitivity,
)
from ai.evaluation.evaluation_service import EvaluationService
from ai.evaluation.exact_plan import best_value
from ai.evaluation.order_value import choices, order_values
from ai.evaluation.real_value import minutes_value, real_rates, scaled
from ai.evaluation.season_spread import TeamOutlook, interval, ranked_score, score_spread
from ai.prediction.prediction import BoxScoreLine, GameBoxScore
from conftest import FIXTURE_RAW, FakeDecisionsClient, FakeMlClient, make_settings
from main import create_app

WEIGHTS = {"points": 1.0, "rebounds_total": 1.0, "assists": 1.0}


def option(name: str, value: float, **uses: int) -> dict:
    return {"name": name, "value": value, "uses": uses}


def by_hand(items: list[dict], limits: list[dict]) -> float | None:
    """Try every choice."""
    values = []
    for chosen in product(*(item["options"] for item in items)):
        used = {limit["resource"]: sum(o["uses"].get(limit["resource"], 0) for o in chosen) for limit in limits}
        if all((limit["lower"] or 0) <= used[limit["resource"]] <= limit["upper"] for limit in limits):
            values.append(sum(o["value"] for o in chosen))
    return max(values, default=None)


def test_the_best_value_is_the_one_of_a_search_of_every_choice() -> None:
    random = Random(1)
    for _ in range(20):
        items = [
            {
                "name": str(player),
                "options": [option("bench", 0.0)]
                + [option(f"play_{m}", random.uniform(-3, 9), minutes=m, players=1) for m in (8, 12, 16)],
            }
            for player in range(5)
        ]
        limits = [
            {"resource": "minutes", "lower": 40, "upper": 40},
            {"resource": "players", "lower": 3, "upper": 4},
        ]
        best, expected = best_value(items, limits), by_hand(items, limits)
        assert best is not None
        assert expected is not None
        assert math.isclose(best, expected)


def test_a_problem_with_no_choice_inside_the_limits_has_no_best_value() -> None:
    items = [{"name": "a", "options": [option("bench", 0.0), option("play", 5.0, minutes=8)]}]
    assert best_value(items, [{"resource": "minutes", "lower": 16, "upper": 16}]) is None


def test_a_lower_limit_that_is_no_whole_number_of_units_rounds_up() -> None:
    items = [{"name": "a", "options": [option("short", 9.0, minutes=8), option("long", 1.0, minutes=16)]}]
    assert best_value(items, [{"resource": "minutes", "lower": 10, "upper": 16}]) == 1.0


def quarter() -> QuarterProblem:
    timeline = ((0, 1, 2, 3, 4), (0, 1, 2, 5, 6), (0, 3, 4, 5, 6))
    budget = tuple(sum(player in lineup for lineup in timeline) for player in range(7))
    values = [[5.0, 4, 3, 2, 1, 1, 1], [1.0, 1, 1, 6, 6, 1, 1], [1.0, 1, 1, 1, 1, 6, 6]]
    return QuarterProblem(
        budget, timeline, quarter_states(budget, 3, timeline[0], timeline, values, 0.6, 0.15, 0.08, 0.0)
    )


def test_the_order_values_follow_the_mdp_and_no_order_beats_it() -> None:
    problem = quarter()
    solved = FakeDecisionsClient().mdp(START, problem.states)["values"][state_name(0, problem.budget, (), 0)]
    values = order_values([problem, problem], 0.6)
    assert math.isclose(values["mdp"], 2 * solved)
    assert values["fixed"] <= values["mdp"]
    assert values["greedy"] <= values["mdp"]
    states, with_choice = choices([problem])
    assert 0 < with_choice < states


def test_the_real_rate_mixes_the_real_and_the_predicted_production() -> None:
    players: Any = SimpleNamespace(
        players=[
            SimpleNamespace(player_id="played", value_per_minute=1.0),
            SimpleNamespace(player_id="sat", value_per_minute=0.5),
            SimpleNamespace(player_id="unknown", value_per_minute=None),
        ]
    )
    lines = [
        BoxScoreLine("played", "", played=True, minutes=30.0, points=40, rebounds=10, assists=0),
        BoxScoreLine("sat", "", played=False, minutes=0.0, points=0, rebounds=0, assists=0),
        BoxScoreLine("new", "", played=True, minutes=10.0, points=0, rebounds=0, assists=0),
    ]
    rates = real_rates(players, GameBoxScore("g", "t", lines), WEIGHTS)
    # (50 + 10 x 1.0) / 40, the predicted rate, and (0 + 10 x the mean rate 0.75) / 20.
    assert rates == {"played": 1.5, "sat": 0.5, "new": 0.375}
    assert minutes_value({"played": 20, "sat": 10}, rates) == 35.0
    # Without a prior only the real production counts, and a player who did not play keeps his predicted rate.
    bare = real_rates(players, GameBoxScore("g", "t", lines), WEIGHTS, 0)
    assert (bare["sat"], bare["new"]) == (0.5, 0.0)


def test_the_minutes_of_an_overtime_are_scaled_to_240() -> None:
    assert scaled({"a": 53.0, "b": 212.0}) == {"a": 48.0, "b": 192.0}
    assert scaled({}) == {}


def test_the_interval_and_the_crps_of_a_spread() -> None:
    assert interval(np.array([0.02, 0.08, 0.8, 0.08, 0.02]), 0.9) == (1, 3)
    certain = np.array([0.0, 0.0, 1.0, 0.0])
    assert ranked_score(certain, 2) == 0.0
    # A certain forecast that is 1 win off costs 1.
    assert ranked_score(certain, 3) == 1.0


def test_a_strength_shift_helps_when_the_teams_are_better_and_worse_than_predicted() -> None:
    outlooks = [TeamOutlook([0.0] * 40, wins) for wins in (8, 14, 26, 32)]
    independent, shifted = score_spread(outlooks, 14.0, 0.0), score_spread(outlooks, 14.0, 6.0)
    assert independent.mae == shifted.mae == 9.0
    assert independent.coverage < shifted.coverage
    assert shifted.crps < independent.crps


def trial(day: int, gain: float, gap: float, orders: dict[str, float]) -> GameTrial:
    return GameTrial(
        day=date(2026, 1, day),
        plan_value=200 + gain,
        values={"real_minutes": 200.0},
        prior_gains={0: gain - 1, 30: gain + 1},
        minutes_mae=5.0,
        planned_players=10,
        real_players=9,
        absent_share=0.05,
        gap=gap,
        seconds=0.5,
        orders=orders,
        states=100,
        choice_states=10,
    )


def test_the_summaries_of_the_trials() -> None:
    orders = {"mdp": 102.0, "fixed": 100.0, "greedy": 102.0}
    trials = [trial(1, 4.0, 0.0, orders), trial(2, -2.0, 1.0, orders), trial(3, 4.0, 2.0, {})]

    plans = compare_plans(trials, same_players=True)
    real = plans.comparisons[0]
    assert (plans.games, plans.value) == (3, 202.0)
    assert real.difference.mean == 2.0
    assert real.difference.low <= 2.0 <= real.difference.high
    assert math.isclose(real.ahead, 2 / 3)

    assert [(check.prior_minutes, check.difference.mean) for check in check_priors(trials)] == [(0, 1.0), (30, 3.0)]

    search = score_search(trials)
    assert (search.mean_gap, search.worst_gap) == (1.0, 2.0)
    assert math.isclose(search.exact_share, 1 / 3)

    # The game with no timeline does not count.
    order = compare_orders(trials)
    assert order.games == 2
    assert math.isclose(order.fixed_gain.mean, 2.0)
    assert order.greedy_gain.mean == 0.0
    assert order.choice_share == 0.1


def test_the_route_answers_the_saved_evaluation(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    client = TestClient(create_app(settings, FakeMlClient(), FakeDecisionsClient()))
    missing = client.get("/evaluation")
    assert missing.status_code == 404
    assert "evaluate.py" in missing.json()["detail"]

    zero = Difference(0.0, 0.0, 0.0)
    evaluation = Evaluation(
        created="2026-12-28",
        season=2025,
        model_versions={"game_result": 1},
        plans=[PlanBacktest(True, 1, 200.0, [], 5.0, 10.0, 9.0, 0.05)],
        prior_checks=[],
        search=SearchQuality(1, 0.5, 0.5, 0.0, 0.7),
        orders=OrderComparison(1, zero, zero, 0.1),
        sensitivity=Sensitivity(0, [], []),
        ranges=[],
        spreads=[],
        shift_scores=[],
        goals=GoalComparison(1, 5, 3, 0.6, 0.5, 0.5),
        policies=PolicyComparison(0, 500, 5, 0.0, 0.0, 0.0, [], []),
    )
    EvaluationService(settings.evaluation_file).save(evaluation)
    body = client.get("/evaluation").json()
    assert body["search"]["mean_gap"] == 0.5
    assert body["goals"]["mdp"] == 0.6


def test_the_route_answers_the_saved_close_games(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    client = TestClient(create_app(settings, FakeMlClient(), FakeDecisionsClient()))
    assert client.get("/evaluation/close-games").status_code == 404

    gain = Difference(3.7, 1.6, 6.0)
    group = MarginGroup("within 5 points", 51, gain, gain, 0.7, 141.0, 135.0)
    EvaluationService(settings.evaluation_file).save_close_games(CloseGames(2025, [group]))

    body = client.get("/evaluation/close-games").json()
    assert body["season"] == 2025
    assert body["groups"][0]["gain"] == {"mean": 3.7, "low": 1.6, "high": 6.0}


def test_a_service_that_is_down_gives_status_503() -> None:
    settings = make_settings(FIXTURE_RAW)
    # Nothing listens on port 1.
    down = replace(settings, database=replace(settings.database, port=1))
    client = TestClient(create_app(down, FakeMlClient(), FakeDecisionsClient()))
    response = client.get("/season/1610612738/games")
    assert response.status_code == 503
    assert response.json()["detail"] == "The database does not answer. Start it and try again."
