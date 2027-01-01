import json
from pathlib import Path

import numpy as np
import pytest

from ai.decision.closing import RealQuarter, RestLimits
from ai.decision.closing_service import (
    LEADS,
    MODEL,
    PLAY,
    REST,
    closing_moves,
    closing_states,
    final_chances,
    lead_moves,
    past_quarter,
    rest_limits,
    state_name,
)

FILE = Path(__file__).parents[1] / "evidence" / "closing_model.json"


@pytest.fixture(scope="module")
def model():
    return MODEL.validate_json(FILE.read_bytes())


def solve(states: dict[str, dict]) -> dict[str, str]:
    """Solve the MDP here. The states come in the order of the time, so the last ones go first."""
    values: dict[str, float] = {}
    policy = {}
    for name in reversed(states):
        if name == "start":
            continue
        totals = {
            action: item["reward"] + sum(chance * values[after] for after, chance in item["next"].items())
            for action, item in states[name].items()
        }
        policy[name] = max(totals, key=totals.__getitem__)
        values[name] = totals[policy[name]]
    return policy


def limits(model, margin: float, price: float) -> list:
    policy = solve(closing_states(model, closing_moves(model, margin), price))
    return [
        rest_limits(np.array([policy[state_name(step, lead)] == REST for lead in LEADS.tolist()]))
        for step in range(len(model.steps))
    ]


def test_the_chances_of_the_next_leads_add_up_to_1(model) -> None:
    for step in model.steps:
        assert lead_moves(step, -1.3).sum(axis=1) == pytest.approx(1)


def test_a_push_moves_the_mean_lead_by_its_points(model) -> None:
    middle = len(LEADS) // 2
    change = (lead_moves(model.steps[0], 1.5) - lead_moves(model.steps[0], 0))[middle] @ LEADS

    assert change == pytest.approx(1.5)


def test_resting_never_raises_the_win_chance(model) -> None:
    last = closing_moves(model, 0)[-1]

    assert (last[REST] @ final_chances() <= last[PLAY] @ final_chances() + 1e-12).all()


def test_the_starters_play_a_close_game_and_rest_in_a_decided_one(model) -> None:
    for limit in limits(model, 0, model.prices["careful"]):
        assert 10 <= limit.ahead <= 30
        assert 10 <= limit.behind <= 30


def test_the_starters_rest_with_a_smaller_lead_when_less_time_is_left(model) -> None:
    ahead = [limit.ahead for limit in limits(model, 0, model.prices["careful"])]

    assert ahead == sorted(ahead, reverse=True)


def test_a_bold_coach_rests_the_starters_with_a_smaller_lead(model) -> None:
    careful, bold = (limits(model, 0, model.prices[risk]) for risk in ("careful", "bold"))

    assert all(b.ahead < c.ahead for b, c in zip(bold, careful, strict=True))


def test_a_favourite_can_rest_its_starters_sooner(model) -> None:
    price = model.prices["careful"]

    assert limits(model, 12, price)[0].ahead < limits(model, -12, price)[0].ahead


@pytest.mark.parametrize("name", ["closing_model.json", "closing_games.json"])
def test_the_app_and_the_report_hold_the_same_numbers(name: str) -> None:
    report = Path(__file__).parents[2] / "reports" / "closing" / name

    assert json.loads(FILE.with_name(name).read_text()) == json.loads(report.read_text())


LIMITS = tuple(RestLimits(ahead, ahead) for ahead in (25, 23, 21, 19, 16, 12))


def test_a_past_game_counts_the_starter_minutes_after_the_rule_says_rest() -> None:
    quarter = RealQuarter(leads=(10, 18, 22, 20, 20, 15, 12), starters=(2, 2, 3, 3, 1, 0), won=True)

    past = past_quarter("1", quarter, LIMITS)

    assert past.rest_step == 2
    assert past.starter_minutes_after == 14
    assert not past.turned


def test_a_comeback_after_the_rule_says_rest_counts_as_turned() -> None:
    quarter = RealQuarter(leads=(-26, -20, -15, -9, -5, -1, 2), starters=(5, 5, 5, 5, 5, 5), won=True)

    assert past_quarter("1", quarter, LIMITS).turned


def test_the_rule_never_says_rest_in_a_close_game() -> None:
    quarter = RealQuarter(leads=(5, 3, 1, -1, 2, 4, 6), starters=(3, 3, 3, 4, 5, 5), won=True)

    past = past_quarter("1", quarter, LIMITS)

    assert past.rest_step is None
    assert past.starter_minutes_after == 0
