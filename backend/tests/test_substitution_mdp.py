import itertools
from dataclasses import replace
from threading import Event, Thread
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ai.decision.planning import MinutesLimits, MinutesPlan, MinutesResult, PlayerMinutes
from ai.decision.request_cache import RequestCache
from ai.decision.routes import substitutions as route
from ai.decision.substitution_mdp import CONTEXTS, Lineup, SubstitutionMdp, build_timeline
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.prediction.prediction import PlayerPrediction
from config import (
    load_rotation_settings,
    load_substitution_mdp_settings,
    load_substitution_settings,
)
from conftest import CONFIG_FILE
from dependencies import get_substitution_mdp_service
from test_minutes import LAST_GAME, TEAM, make_client

ROTATION = load_rotation_settings(CONFIG_FILE)
SUBSTITUTION = load_substitution_settings(CONFIG_FILE)
MDP_SETTINGS = load_substitution_mdp_settings(CONFIG_FILE)
MINUTES = [36, 36, 36, 32, 32, 28, 24, 16, 0, 0]
IDS = [f"p{i}" for i in range(len(MINUTES))]
PATH = "/season/team/games/game/substitutions"


def transition(persistence: float) -> np.ndarray:
    matrix = np.full((3, 3), (1 - persistence) / 2)
    np.fill_diagonal(matrix, persistence)
    return matrix


def tiny_mdp() -> SubstitutionMdp:
    """6 players, 2 quarters of 2 blocks, 2 players on court. Player 0 and 1 start."""
    return SubstitutionMdp(
        budgets=[[2, 1, 1, 0, 0, 0], [0, 0, 1, 1, 1, 1]],
        starters=[True, True, False, False, False, False],
        base=[5.0, 4.0, 3.0, 6.0, 2.0, 7.0],
        bonus=[[0.0] * 6, [0.0, 3.0, 0.0, 1.0, 0.0, 2.0], [1.0, 0.0, 4.0, 0.0, 2.0, 0.0]],
        transition=transition(0.6),
        fatigue=0.1,
        substitution_cost=0.3,
        block_share=0.25,
        max_run=9,
        max_states=100000,
    )


def brute_force(mdp: SubstitutionMdp) -> float:
    """Solve the tiny game by listing every legal sequence of lineups and doing expectimax on the prefixes."""
    pairs = list(itertools.combinations(range(6), 2))
    sequences = []
    for seq in itertools.product(pairs, repeat=4):
        if seq[0] != (0, 1):
            continue
        spent = [[sum(i in lineup for lineup in seq[q * 2 : q * 2 + 2]) for i in range(6)] for q in range(2)]
        if spent == mdp.budgets:
            sequences.append(seq)

    def reward(prefix: tuple, lineup: tuple, context: int) -> float:
        total = 0.0
        for i in lineup:
            streak = 0
            for earlier in reversed(prefix):
                if i not in earlier:
                    break
                streak += 1
            total += (mdp.base[i] + mdp.bonus[context][i]) * max(0.0, 1 - mdp.fatigue * streak)
        entering = len(set(lineup) - set(prefix[-1])) if prefix else 0
        return total * mdp.block_share - mdp.substitution_cost * entering

    def best(prefix: tuple, context: int) -> float:
        if len(prefix) == 4:
            return 0.0
        options = {seq[len(prefix)] for seq in sequences if seq[: len(prefix)] == prefix}
        return max(
            reward(prefix, lineup, context)
            + sum(mdp.transition[context, c] * best((*prefix, lineup), c) for c in range(3))
            for lineup in options
        )

    return best((), 0)


def test_the_dp_equals_brute_force_on_a_tiny_game() -> None:
    mdp = tiny_mdp()

    assert mdp.value(mdp.initial()) == pytest.approx(brute_force(mdp))
    assert mdp.expected(mdp.mdp_action) == pytest.approx(brute_force(mdp))


def test_the_policies_on_the_tiny_game() -> None:
    mdp = tiny_mdp()
    fixed: list[Lineup] = [(0, 1), (0, 2), (2, 3), (4, 5)]
    values = {
        "mdp": mdp.expected(mdp.mdp_action),
        "fixed": mdp.expected(mdp.fixed_action(fixed)),
        "greedy": mdp.expected(mdp.greedy_action),
    }
    assert values["mdp"] >= values["fixed"] - 1e-9
    assert values["mdp"] >= values["greedy"] - 1e-9


def test_the_timeline_follows_the_rules() -> None:
    timeline = build_timeline(MINUTES, [i < 5 for i in range(10)], 12, 4, 5, 3)

    assert timeline is not None
    assert len(timeline) == 12
    assert timeline[0] == (0, 1, 2, 3, 4)
    for lineup in timeline:
        assert len(set(lineup)) == 5
    for i, minutes in enumerate(MINUTES):
        assert sum(i in lineup for lineup in timeline) == minutes // 4


def test_the_timeline_is_none_when_the_starters_do_not_fit() -> None:
    assert build_timeline(MINUTES, [i < 4 for i in range(10)], 12, 4, 5, 3) is None


LIMITS = MinutesLimits(
    total=240, min_player=0, max_player=48, min_rotation=5, max_rotation=10, max_tired=28, min_starter=24, step=4
)


def fake_service(settings=MDP_SETTINGS) -> SubstitutionMdpService:
    plan = MinutesPlan(0.0, 0.0, True, tuple(PlayerMinutes(i, m) for i, m in zip(IDS, [*MINUTES], strict=True)))
    minutes_service = MagicMock(minutes=lambda *_: MinutesResult(None, plan, LIMITS))
    ranking_service = MagicMock(
        ranking=lambda *_: SimpleNamespace(
            players=[SimpleNamespace(player_id=player_id, starter=i < 5) for i, player_id in enumerate(IDS)]
        )
    )
    players = [
        SimpleNamespace(player_id=player_id, prediction=PlayerPrediction(10 + 2 * i, 3 + i % 4, 2 + i % 3, "model"))
        for i, player_id in enumerate(IDS)
    ]
    game_players_service = MagicMock(players=lambda *_: SimpleNamespace(players=players))
    return SubstitutionMdpService(
        ROTATION, SUBSTITUTION, settings, minutes_service, ranking_service, game_players_service
    )


def run(service: SubstitutionMdpService):
    return service.substitutions("team", "game", [], {})


def test_the_policies_spend_the_minutes_plan() -> None:
    result = run(fake_service())

    assert result.lock_error is None
    assert result.blocks == 12
    assert result.states > 0
    assert [path.context for path in result.paths] == list(CONTEXTS)
    for lineups in [result.fixed, *(path.lineups for path in result.paths)]:
        assert len(lineups) == 12
        assert set(lineups[0]) == set(IDS[:5])
        for lineup in lineups:
            assert len(set(lineup)) == 5
        for quarter in range(4):
            fixed_count = [sum(p in lineup for lineup in result.fixed[quarter * 3 : quarter * 3 + 3]) for p in IDS]
            count = [sum(p in lineup for lineup in lineups[quarter * 3 : quarter * 3 + 3]) for p in IDS]
            assert sum(count) == 15
            assert count == fixed_count
        for player_id, minutes in zip(IDS, MINUTES, strict=True):
            assert sum(player_id in lineup for lineup in lineups) == minutes // 4


def test_the_mdp_is_at_least_as_good_as_the_other_policies() -> None:
    result = run(fake_service())
    values = {value.policy: value.expected_value for value in result.policies}

    assert list(values) == ["mdp", "fixed", "greedy"]
    assert values["mdp"] >= values["fixed"] - 1e-9
    assert values["mdp"] >= values["greedy"] - 1e-9
    gain = result.simulated_gain
    assert gain.paths == MDP_SETTINGS.paths
    assert gain.low <= gain.mean <= gain.high


def test_the_result_is_the_same_for_the_same_seed() -> None:
    service = fake_service(replace(MDP_SETTINGS, seed=3))

    first, second = run(service), run(service)
    assert first.simulated_gain == second.simulated_gain
    assert first.policies == second.policies
    assert first.paths == second.paths
    assert run(fake_service(replace(MDP_SETTINGS, seed=4))).policies == first.policies


def test_too_many_states_give_a_message() -> None:
    result = run(fake_service(replace(MDP_SETTINGS, max_states=3)))

    assert result.lock_error is None
    assert result.error
    assert "states" in result.error
    assert result.policies == ()
    assert result.paths == ()


def test_a_capped_even_game_stops_quickly() -> None:
    even = [32, 32, 28, 28, 28, 24, 24, 20, 12, 12]
    original = list(MINUTES)
    MINUTES[:] = even
    try:
        service = fake_service(replace(MDP_SETTINGS, max_states=5000))
        started = perf_counter()
        result = run(service)
    finally:
        MINUTES[:] = original

    assert perf_counter() - started < 3
    assert result.error
    assert result.policies == ()


def test_the_substitutions_route_has_the_contract_fields() -> None:
    app = FastAPI()
    service = fake_service()
    app.dependency_overrides[get_substitution_mdp_service] = lambda: service
    app.include_router(route.router)
    response = TestClient(app).post(PATH, json={"comparisons": [], "locks": {}})

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "lock_error",
        "error",
        "block_minutes",
        "blocks",
        "contexts",
        "policies",
        "simulated_gain",
        "paths",
        "fixed",
        "states",
        "seconds",
    }
    assert body["block_minutes"] == 4
    assert body["contexts"] == list(CONTEXTS)
    assert [policy["policy"] for policy in body["policies"]] == ["mdp", "fixed", "greedy"]
    assert set(body["simulated_gain"]) == {"mean", "low", "high", "paths"}
    assert [path["context"] for path in body["paths"]] == list(CONTEXTS)
    assert len(body["paths"][0]["lineups"]) == 12
    assert len(body["fixed"][0]) == 5


def test_the_substitutions_route_gives_the_lock_error_of_the_minutes_plan(tmp_path) -> None:
    client = make_client(tmp_path, 240)
    comparisons = client.get("/planning/criteria").json()["presets"][0]["comparisons"]
    response = client.post(
        f"/season/{TEAM}/games/{LAST_GAME}/substitutions", json={"comparisons": comparisons, "locks": {}}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["lock_error"]
    assert body["error"] is None
    assert body["policies"] == []
    assert body["paths"] == []
    assert body["fixed"] == []


def test_a_slow_compute_does_not_block_another_key() -> None:
    cache: RequestCache[int] = RequestCache()
    started = Event()
    release = Event()

    def slow() -> int:
        started.set()
        release.wait(timeout=10)
        return 1

    worker = Thread(target=lambda: cache.get(("slow",), slow))
    worker.start()
    assert started.wait(timeout=10)
    try:
        assert cache.get(("fast",), lambda: 2) == 2
    finally:
        release.set()
        worker.join()
    assert cache.get(("slow",), lambda: 99) == 1


def test_the_cache_keeps_the_last_keys_only() -> None:
    cache: RequestCache[int] = RequestCache(size=2)
    for key in range(3):
        cache.get((key,), lambda key=key: key)

    assert cache.get((0,), lambda: 10) == 10
    assert cache.get((2,), lambda: 20) == 2
