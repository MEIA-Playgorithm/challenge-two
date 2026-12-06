import pytest

from ai.decision.assignment import (
    NoStartingFiveError,
    assign_starters,
    build_assignment,
    greedy_starters_objective,
    read_assignment,
)
from ai.decision.planning import StarterCandidate
from ai.decision.starters import choose_starters
from conftest import FakeDecisionsClient

OFF = 0.8
THRESHOLD = 0.5


def candidate(player_id: str, closeness: float, availability: float = 1.0) -> StarterCandidate:
    return StarterCandidate(player_id, player_id[0].upper(), closeness, availability)


def team() -> list[StarterCandidate]:
    return [
        candidate("g1", 0.9),
        candidate("g2", 0.8),
        candidate("g3", 0.55),
        candidate("f1", 0.6),
        candidate("f2", 0.5),
        candidate("c1", 0.45),
        candidate("c2", 0.3),
    ]


def test_the_problem_has_a_variable_for_each_player_and_slot() -> None:
    problem = build_assignment(team(), {}, OFF)

    assert len(problem["variables"]) == 7 * 5
    assert problem["variables"][:6] == ["start_0_0", "start_0_1", "start_0_2", "start_0_3", "start_0_4", "start_1_0"]
    assert set(problem["maximize"]) == set(problem["variables"])


def test_the_goal_is_the_closeness_times_the_position_fit() -> None:
    maximize = build_assignment(team(), {}, OFF)["maximize"]

    # The slots are G, G, F, F and C. Player 0 is a guard, player 5 is a center.
    assert [maximize[f"start_0_{s}"] for s in range(5)] == pytest.approx([0.9, 0.9, 0.9 * OFF, 0.9 * OFF, 0.9 * OFF])
    assert [maximize[f"start_5_{s}"] for s in range(5)] == pytest.approx([0.45 * OFF] * 4 + [0.45])


def test_each_slot_takes_1_player_and_each_player_at_most_1_slot() -> None:
    constraints = build_assignment(team(), {}, OFF)["constraints"]

    slots, players = constraints[:5], constraints[5:]
    assert slots[2] == {"terms": {f"start_{p}_2": 1 for p in range(7)}, "lower": 1, "upper": 1}
    assert len(players) == 7
    assert players[3] == {"terms": {f"start_3_{s}": 1 for s in range(5)}, "upper": 1}


def test_a_locked_starter_takes_exactly_1_slot() -> None:
    constraints = build_assignment(team(), {"c2": "starter"}, OFF)["constraints"]

    assert constraints[5 + 6] == {"terms": {f"start_6_{s}": 1 for s in range(5)}, "lower": 1, "upper": 1}
    assert "lower" not in constraints[5]


def test_the_assignment_reads_the_slots_from_the_values() -> None:
    players = team()
    problem = build_assignment(players, {}, OFF)
    values = dict.fromkeys(problem["variables"], 0) | {"start_0_0": 1, "start_1_1": 1, "start_3_2": 1, "start_4_3": 1}
    values["start_5_4"] = 1

    result = read_assignment(players, values, OFF)

    assert result.slots == {"g1": "G", "g2": "G", "f1": "F", "f2": "F", "c1": "C"}
    assert result.objective == pytest.approx(0.9 + 0.8 + 0.6 + 0.5 + 0.45)


def test_a_player_in_another_slot_counts_the_off_position_fit() -> None:
    players = [candidate("g1", 0.9), candidate("f1", 0.5)]

    result = read_assignment(players, {"start_0_0": 1, "start_1_4": 1}, OFF)

    assert result.slots == {"g1": "G", "f1": "C"}
    assert result.objective == pytest.approx(0.9 + 0.5 * OFF)


def test_the_service_gets_only_the_players_who_may_start() -> None:
    decisions = FakeDecisionsClient()
    players = team()
    players[0] = candidate("g1", 0.9, availability=0.2)

    result = assign_starters(decisions, players, {"c2": "out"}, OFF, THRESHOLD)
    assign_starters(decisions, players, {"g1": "starter"}, OFF, THRESHOLD)
    without_lock, with_lock = decisions.requests["start"]

    # g1 (low availability) and c2 (out) have no variables: 5 players are left. The fake puts player p in slot p.
    assert len(without_lock["variables"]) == 5 * 5
    assert len(with_lock["variables"]) == 7 * 5
    assert result.slots == {"g2": "G", "g3": "G", "f1": "F", "f2": "F", "c1": "C"}


def test_fewer_than_5_players_who_may_start_have_no_solution() -> None:
    decisions = FakeDecisionsClient()
    players = [candidate("g1", 0.9), candidate("g2", 0.8), candidate("f1", 0.7), candidate("f2", 0.6)]
    players += [candidate("c1", 0.5, availability=0.1), candidate("c2", 0.4, availability=0.1)]

    with pytest.raises(NoStartingFiveError, match="Only 4 players can start"):
        assign_starters(decisions, players, {}, OFF, THRESHOLD)
    with pytest.raises(NoStartingFiveError):
        assign_starters(decisions, players, {"c1": "out"}, OFF, THRESHOLD)
    assert assign_starters(decisions, players, {"c1": "starter"}, OFF, THRESHOLD).slots
    # The service gets no request with too few players.
    assert len(decisions.requests["start"]) == 1


def test_an_infeasible_answer_has_no_solution() -> None:
    decisions = FakeDecisionsClient()
    decisions.answers["start"] = lambda _request: None

    with pytest.raises(NoStartingFiveError, match="No starting five fits"):
        assign_starters(decisions, team(), {}, OFF, THRESHOLD)


def test_the_greedy_fill_beats_nothing_but_takes_the_best_player_of_each_position() -> None:
    players = [
        candidate("g1", 0.9),
        candidate("g2", 0.8),
        candidate("f1", 0.7),
        candidate("f2", 0.6),
        candidate("f3", 0.5),
        candidate("c1", 0.1),
    ]

    # The only center is weak. The greedy fill starts him anyway.
    assert greedy_starters_objective(players, {}, OFF, THRESHOLD) == pytest.approx(0.9 + 0.8 + 0.7 + 0.6 + 0.1)


def test_the_greedy_fill_starts_every_locked_guard() -> None:
    players = [
        candidate("f1", 0.95),
        candidate("f2", 0.94),
        candidate("c1", 0.93),
        candidate("g1", 0.5),
        candidate("g2", 0.4),
        candidate("g3", 0.3),
        candidate("f3", 0.2),
    ]
    locks = dict.fromkeys(["g1", "g2", "g3"], "starter")
    ordered = [(c.player_id, c.position) for c in players]

    starters = choose_starters(ordered, locks)
    greedy = greedy_starters_objective(players, locks, OFF, THRESHOLD)

    assert {"g1", "g2", "g3"} <= starters
    assert len(starters) == 5
    assert greedy < 0.95 + 0.94 + 0.93 + 0.5 + 0.4 + 0.3


def solving_client() -> FakeDecisionsClient:
    """A decisions client that solves the starting five by search, not by its scripted answer."""
    decisions = FakeDecisionsClient()
    del decisions.answers["start"]
    return decisions


def test_the_assignment_beats_the_greedy_fill() -> None:
    # The only center is weak. A forward off position at C gives more than the center.
    players = [
        candidate("g1", 0.9),
        candidate("g2", 0.8),
        candidate("f1", 0.7),
        candidate("f2", 0.6),
        candidate("f3", 0.5),
        candidate("c1", 0.1),
    ]

    result = assign_starters(solving_client(), players, {}, OFF, THRESHOLD)
    greedy = greedy_starters_objective(players, {}, OFF, THRESHOLD)

    assert result.slots["f3"] == "C"
    assert "c1" not in result.slots
    assert result.objective == pytest.approx(0.9 + 0.8 + 0.7 + 0.6 + 0.5 * OFF)
    assert result.objective > greedy


def test_three_locked_guards_put_one_off_position() -> None:
    locks = dict.fromkeys(["g1", "g2", "g3"], "starter")

    result = assign_starters(solving_client(), team(), locks, OFF, THRESHOLD)

    assert set(locks) <= set(result.slots)
    assert sorted(result.slots[g] for g in locks).count("G") == 2
