from dataclasses import replace
from datetime import date

from ai.decision.planning import (
    DecisionSettings,
    GamePlan,
    PlayerMinutes,
    RotationSettings,
    Starter,
    SubstitutionSettings,
)
from ai.evaluation.sensitivity import (
    GameChanges,
    PlanChange,
    PlannerSettings,
    order_variants,
    plan_change,
    plan_variants,
    summarize,
)
from config import load_minutes_settings
from conftest import FIXTURE_RAW, make_settings

DAY = date(2026, 1, 1)
BASE = PlannerSettings(
    RotationSettings(4, 4, {"points": 1.0, "rebounds_total": 1.2, "assists": 1.5}, (5.0, 2.0, 3.0)),
    DecisionSettings(
        off_position_fit=0.8, starter_bonus=0.05, minutes_change_cost=0.05, lineup_weight=1.0, margin_weight=0.0
    ),
    load_minutes_settings(make_settings(FIXTURE_RAW).config_file),
    SubstitutionSettings(persistence=0.6, substitution_cost=0.15, fatigue=0.08, order_bonus=0.2),
)


def test_each_variant_changes_1_setting() -> None:
    for variant in plan_variants(BASE):
        assert variant.value != variant.used
        parts = [
            variant.settings.rotation != BASE.rotation,
            variant.settings.decision != BASE.decision,
            variant.settings.substitution != BASE.substitution,
        ]
        assert parts.count(True) == 1

    first = plan_variants(BASE)[0]
    assert (first.setting, first.used, first.value) == ("weight of rebounds_total", 1.2, 0.6)
    assert first.settings.rotation.weights == {"points": 1.0, "rebounds_total": 0.6, "assists": 1.5}

    persistence = order_variants(BASE)[1]
    assert persistence.settings == replace(BASE, substitution=SubstitutionSettings(0.9, 0.15, 0.08, 0.2))


def test_the_change_of_a_plan_counts_the_moved_minutes_and_the_new_starters() -> None:
    def plan(starters: str, minutes: dict[str, int]) -> GamePlan:
        chosen = tuple(PlayerMinutes(player, played) for player, played in minutes.items())
        return GamePlan(tuple(Starter(player, "G") for player in starters), chosen, 0.0, True, 0.0, ())

    used, other = plan("abcde", {"a": 20, "b": 12}), plan("abcdf", {"a": 12, "f": 20})
    # Player a loses 8 minutes and player b 12, and player f gets the 20.
    assert plan_change(DAY, used, other, {"a": 1.0, "b": 1.0, "f": 2.0}) == PlanChange(DAY, 20.0, 1, 20.0)


def test_the_summary_is_the_mean_of_the_games() -> None:
    plans, orders = len(plan_variants(BASE)), len(order_variants(BASE))
    games = [
        GameChanges([PlanChange(DAY, 8.0, 1, 2.0)] * plans, [{"fixed": 1.0, "greedy": 0.5}] * orders),
        GameChanges([PlanChange(DAY, 4.0, 0, -1.0)] * plans, [{"fixed": 2.0, "greedy": 0.0}] * orders),
    ]
    result = summarize(BASE, games)
    row = result.plans[0]
    assert (result.games, len(result.plans)) == (2, plans)
    assert (row.minutes_moved, row.starters_changed, row.difference.mean) == (6.0, 0.5, 0.5)
    assert [(order.fixed_gain, order.greedy_gain) for order in result.orders] == [(1.5, 0.25)] * orders
