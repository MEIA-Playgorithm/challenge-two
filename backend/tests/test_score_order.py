import pytest

from ai.decision.planning import SubstitutionSettings
from ai.decision.substitution_mdp_service import QuarterProblem
from ai.decision.substitution_states import quarter_states
from ai.evaluation.score_order import LEAD_KEPT, MARGINS, margin_chances, score_order
from ai.evaluation.what_ifs import half_block_settings

TIMELINE = ((0, 1, 2, 3, 4), (0, 1, 2, 3, 5), (0, 1, 2, 4, 5))
BUDGET = (3, 3, 3, 2, 2, 2)


def quarter(values: list[float]) -> QuarterProblem:
    by_context = [values, values, values]
    return QuarterProblem(BUDGET, TIMELINE, quarter_states(BUDGET, 3, (), TIMELINE, by_context, 0.6, 0.15, 0.08, 0.0))


def test_the_margin_chances_add_up_to_1_and_the_lead_mostly_stays() -> None:
    chances = margin_chances()

    assert chances.sum(axis=1) == pytest.approx(1.0)
    row = int((MARGINS == 10).argmax())
    assert float(chances[row] @ MARGINS) == pytest.approx(10 * LEAD_KEPT, abs=0.01)


def test_the_best_order_is_never_below_the_others_and_the_worst_never_above() -> None:
    order = score_order(quarter([9.0, 8.0, 7.0, 6.0, 2.0, 5.0]), 0.05, (-5, 0, 5))

    for margin in (-5, 0, 5):
        assert order.worst[margin] <= order.fixed[margin] <= order.best[margin]
        assert order.production[margin] <= order.best[margin]
    assert order.best[-5] < order.best[0] < order.best[5]


def test_without_a_weight_the_order_changes_nothing_and_a_tie_is_even() -> None:
    order = score_order(quarter([9.0, 8.0, 7.0, 6.0, 2.0, 5.0]), 0.0, (0,))

    assert order.best[0] == pytest.approx(0.5)
    assert order.worst[0] == pytest.approx(order.best[0])


def test_2_half_blocks_keep_the_context_as_often_as_a_block() -> None:
    half = half_block_settings(
        SubstitutionSettings(persistence=0.6, substitution_cost=0.15, fatigue=0.08, order_bonus=0.2)
    )

    stay, move = half.persistence, (1 - half.persistence) / 2
    assert stay * stay + 2 * move * move == pytest.approx(0.6)
    assert half.fatigue == pytest.approx(0.04)
    assert half.order_bonus == pytest.approx(0.1)
