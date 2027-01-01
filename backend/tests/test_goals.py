from typing import cast

import pytest

from ai.decision.goals import GoalMeasures, GoalsRequest
from ai.decision.goals_service import alternative_request, gains, key_players, rank_plans
from ai.decision.planning import PlanScore
from ai.decision.priorities import pair_weights
from ai.prediction.prediction import GamePlayer
from errors import InvalidDataError

SCORE = cast("PlanScore", None)
PLANS = [
    ("Win", SCORE, GoalMeasures(0.64, 140, 20)),
    ("Rest", SCORE, GoalMeasures(0.62, 112, 30)),
    ("Young", SCORE, GoalMeasures(0.61, 120, 70)),
    ("Beaten", SCORE, GoalMeasures(0.61, 130, 20)),
]


class Player:
    def __init__(self, player_id: str, age: float, minutes: float, availability: float = 1.0) -> None:
        self.player_id = player_id
        self.age = age
        self.predicted_minutes = minutes
        self.availability = availability


def players(*items: Player) -> list[GamePlayer]:
    return cast("list[GamePlayer]", list(items))


@pytest.mark.parametrize("goal", ["win", "rest", "young"])
def test_a_coach_with_1_goal_gets_the_best_plan_for_it(goal: str) -> None:
    weights = {"win": 0.0, "rest": 0.0, "young": 0.0, goal: 1.0}

    best = rank_plans(PLANS, weights)[0]

    assert best.name == goal.capitalize()
    assert best.points == 1


def test_a_plan_that_loses_in_every_goal_is_beaten() -> None:
    beaten = {plan.name: plan.beaten_by for plan in rank_plans(PLANS, {"win": 0.4, "rest": 0.3, "young": 0.3})}

    assert beaten == {"Win": None, "Rest": None, "Young": None, "Beaten": "Rest"}


def test_a_goal_where_all_the_plans_are_equal_gives_no_points() -> None:
    same = [(name, SCORE, GoalMeasures(measures.win, measures.key_minutes, 0)) for name, _, measures in PLANS]

    assert {plan.points for plan in rank_plans(same, {"win": 0.0, "rest": 0.0, "young": 1.0})} == {0}


def test_fewer_minutes_of_the_key_players_mean_more_rest() -> None:
    assert gains(GoalMeasures(0.5, 112, 0))[1] > gains(GoalMeasures(0.5, 140, 0))[1]


def test_young_players_first_caps_only_the_others() -> None:
    request = alternative_request(players(Player("a", 23.4, 20), Player("b", 24.1, 30)), GoalsRequest(), 10, None, 28)

    assert request.caps == {"b": 28}


def test_a_player_who_is_out_is_not_a_key_player() -> None:
    team = players(*(Player(str(i), 25, 40 - i) for i in range(6)), Player("out", 25, 45, 0.0))

    assert key_players(team, {"0"}) == ("1", "2", "3", "4", "5")


def test_the_weights_follow_the_pairs() -> None:
    weights, ratio = pair_weights(
        ("win", "rest", "young"), [("win", "rest", 2), ("win", "young", 4), ("rest", "young", 2)]
    )

    assert weights == pytest.approx({"win": 4 / 7, "rest": 2 / 7, "young": 1 / 7})
    assert ratio == pytest.approx(0)


def test_a_pair_of_1_goal_is_wrong() -> None:
    with pytest.raises(InvalidDataError):
        pair_weights(("win", "rest", "young"), [("win", "win", 2)])
