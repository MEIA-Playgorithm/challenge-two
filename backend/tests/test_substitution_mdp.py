from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from ai.decision.planning import (
    GamePlan,
    PlanLimits,
    PlanPlayer,
    PlanRequest,
    PlanResult,
    PlayerMinutes,
    Starter,
)
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.decision.substitution_states import CONTEXTS, quarter_states, state_name
from ai.decision.substitution_timeline import build_timeline, keep_a_starter
from ai.prediction.prediction import GamePlayer, PlayerPrediction
from config import load_rotation_settings, load_substitution_settings
from conftest import CONFIG_FILE, FakeDecisionsClient

ROTATION = load_rotation_settings(CONFIG_FILE)
SUBSTITUTION = load_substitution_settings(CONFIG_FILE)
MINUTES = [36, 36, 36, 32, 32, 28, 24, 16]
IDS = [f"p{i}" for i in range(len(MINUTES))]


def test_the_timeline_follows_the_rules() -> None:
    timeline = build_timeline(MINUTES, [i < 5 for i in range(8)], 4, 5, 3, ROTATION.starter_pattern)

    assert timeline is not None
    assert timeline[0] == (0, 1, 2, 3, 4)
    for i, minutes in enumerate(MINUTES):
        assert sum(i in lineup for lineup in timeline) == minutes // 4
    assert build_timeline(MINUTES, [i < 4 for i in range(8)], 4, 5, 3, ROTATION.starter_pattern) is None


def test_the_starters_open_the_second_half_and_the_players_with_most_minutes_close_the_game() -> None:
    # Player 4 starts and player 5 comes from the bench with more minutes.
    minutes = [36, 36, 32, 28, 20, 32, 20, 20, 16]

    timeline = build_timeline(minutes, [i < 5 for i in range(9)], 4, 5, 3, ROTATION.starter_pattern)

    assert timeline is not None
    assert timeline[0] == (0, 1, 2, 3, 4)
    assert timeline[6] == (0, 1, 2, 3, 4)
    assert timeline[-1] == (0, 1, 2, 3, 5)
    assert [sum(i in lineup for lineup in timeline) for i in range(9)] == [value // 4 for value in minutes]


def test_a_starter_stays_on_court_while_the_starters_have_blocks_left() -> None:
    # The plan of Boston against Miami, 6 February 2026. Its starters spend their blocks before block 11.
    minutes = [36, 32, 32, 28, 28, 20, 20, 16, 16, 12]

    timeline = build_timeline(minutes, [i < 5 for i in range(10)], 4, 5, 3, ROTATION.starter_pattern)

    assert timeline is not None
    assert [block for block, lineup in enumerate(timeline) if not any(i < 5 for i in lineup)] == [10]
    assert [sum(i in lineup for lineup in timeline) for i in range(10)] == [value // 4 for value in minutes]


def test_a_player_who_must_play_is_not_replaced_by_a_starter() -> None:
    starters = [False, False, True]

    assert keep_a_starter([0, 1, 2], starters, [False, True, True], 2) == [0, 2]
    assert keep_a_starter([0, 1, 2], starters, [False, False, True], 2) == [0, 1]
    assert keep_a_starter([0, 1], starters, [True, True, True], 2) == [0, 1]


def test_half_blocks_read_the_same_pattern() -> None:
    timeline = build_timeline(MINUTES, [i < 5 for i in range(8)], 2, 5, 6, ROTATION.starter_pattern)

    assert timeline is not None
    assert len(timeline) == 24
    assert timeline[0] == (0, 1, 2, 3, 4)


def test_a_player_who_keeps_his_usual_block_adds_the_order_bonus() -> None:
    budget = (1, 1, 1, 1)
    values = [[1.0, 1.0, 1.0, 1.0]] * 3

    states = quarter_states(budget, 2, (), ((0, 1), (2, 3)), values, 0.6, 0.0, 0.0, 0.2)

    first = states[state_name(0, budget, (), 0)]
    assert first["0 1"]["reward"] == pytest.approx(2.4)
    assert first["0 2"]["reward"] == pytest.approx(2.2)
    assert first["2 3"]["reward"] == pytest.approx(2.0)


def test_the_states_of_a_quarter_open_with_the_starters_and_charge_each_player_who_enters() -> None:
    budget = (2, 1, 1)
    values = [[1.0, 2.0, 3.0]] * 3

    states = quarter_states(budget, 2, (0, 1), ((), ()), values, 0.6, 0.5, 0.0, 0.2)

    first = states[state_name(0, budget, (), 0)]
    # The first block of the quarter is the starting five and costs no substitution.
    assert list(first) == ["0 1"]
    assert first["0 1"]["reward"] == 3.0
    after = state_name(1, (1, 0, 1), (1, 1, 0), 0)
    assert first["0 1"]["next"][after] == 0.6
    # Player 0 has 1 block left and must play. Player 2 enters.
    assert states[after] == {"0 2": {"reward": 3.5, "next": {}}}
    assert set(states["start"]["start"]["next"]) == {state_name(0, budget, (), context) for context in range(3)}


def test_a_player_loses_value_for_each_block_in_a_row_and_a_block_on_the_bench_rests_him() -> None:
    budget = (3, 2, 1)
    values = [[1.0, 10.0, 100.0]] * 3

    states = quarter_states(budget, 3, (0, 1), ((), (), ()), values, 1.0, 0.0, 0.1, 0.2)

    # Players 0 and 1 come with 1 block in a row. Player 2 is fresh.
    second = states[state_name(1, (2, 1, 1), (1, 1, 0), 0)]
    assert second["0 1"]["reward"] == pytest.approx(0.9 + 9.0)
    assert second["0 2"]["reward"] == pytest.approx(0.9 + 100.0)
    # After the block on the bench, player 1 is fresh again. Player 0 comes with 2 blocks in a row.
    assert states[state_name(2, (1, 1, 0), (2, 0, 1), 0)]["0 1"]["reward"] == pytest.approx(0.8 + 10.0)


def game_player(player_id: str) -> GamePlayer:
    return GamePlayer(
        player_id=player_id,
        name=player_id,
        position="G",
        age=None,
        minutes=30.0,
        points=10.0,
        rebounds=5.0,
        assists=3.0,
        fatigue=0.0,
        days_since_last_game=2,
        form=0.0,
        status=None,
        status_reason=None,
        cutoff=date(2024, 1, 1),
        missed_games=0,
        availability=1.0,
        prediction=PlayerPrediction(10.0, 5.0, 3.0, "average"),
        spread=None,
        minutes_prediction=None,
        ranges=None,
        value_per_minute=1.0,
        role=None,
    )


def run(decisions: FakeDecisionsClient):
    plan = GamePlan(
        starters=tuple(Starter(player_id, slot) for player_id, slot in zip(IDS[:5], "GGFFC", strict=True)),
        minutes=tuple(PlayerMinutes(i, m) for i, m in zip(IDS, MINUTES, strict=True)),
        objective=0.0,
        feasible=True,
        seconds=0.0,
        history=(),
    )
    planned = tuple(
        PlanPlayer(player_id, player_id, "G", 30.0, 1.0, 30.0, 0.5 + 0.1 * i, tired=False, can_start=True)
        for i, player_id in enumerate(IDS)
    )
    result = PlanResult(None, {}, planned, plan, PlanLimits(240, 8, 36, 5, 10, 28, 20, 4), ())
    plan_service = MagicMock(plan_with=lambda *_: result)
    players = SimpleNamespace(players=[game_player(player_id) for player_id in IDS])
    service = SubstitutionMdpService(
        ROTATION, SUBSTITUTION, plan_service, MagicMock(players=lambda *_: players), decisions
    )
    return service.substitutions("team", "game", PlanRequest())


def test_the_lineups_of_each_context_keep_the_minutes_of_the_plan() -> None:
    decisions = FakeDecisionsClient()

    result = run(decisions)

    assert result.error is None
    assert result.blocks == 12
    assert len(decisions.mdp_requests) == 4
    assert result.states == sum(len(request["states"]) for request in decisions.mdp_requests)
    assert result.expected_value > 0
    assert [path.context for path in result.paths] == list(CONTEXTS)
    for path in result.paths:
        assert set(path.lineups[0]) == set(IDS[:5])
        assert all(len(set(lineup)) == 5 for lineup in path.lineups)
        for player_id, minutes in zip(IDS, MINUTES, strict=True):
            assert sum(player_id in lineup for lineup in path.lineups) == minutes // 4
