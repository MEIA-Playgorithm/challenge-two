import math

import numpy as np
import pytest

from ai.evaluation.genetic_policy import evolve_policy
from ai.evaluation.policy_comparison import GamePolicies, compare_policies, summarize_policies
from ai.evaluation.policy_tables import (
    best_policy,
    context_paths,
    expected_values,
    policy_tables,
    simulated_values,
    with_persistence,
)
from test_evaluation import quarter

PERSISTENCE = 0.6  # The one of the states of quarter().


def test_no_policy_beats_the_mdp_and_the_genetic_one_stays_legal() -> None:
    tables = policy_tables([quarter(), quarter()], PERSISTENCE)
    best = expected_values(tables, best_policy(tables)[None])[0]
    random = np.random.default_rng(1).integers(0, tables.options, size=(200, len(tables.options)))
    assert expected_values(tables, random).max() <= best + 1e-9

    genetic = evolve_policy(tables, 42)
    assert (genetic < tables.options).all()
    value = expected_values(tables, genetic[None])[0]
    assert np.median(expected_values(tables, random)) < value <= best + 1e-9


def test_the_simulation_agrees_with_the_expected_value() -> None:
    tables = policy_tables([quarter()], PERSISTENCE)
    policy = best_policy(tables)
    values = simulated_values(tables, policy, context_paths(20_000, 1, 3, PERSISTENCE, 1))
    error = values.std() / math.sqrt(len(values))
    assert abs(values.mean() - expected_values(tables, policy[None])[0]) < 4 * error


def test_the_contexts_start_balanced_and_stay_with_the_persistence() -> None:
    assert (context_paths(50, 4, 3, 1.0, 1) == 0).all()
    contexts = context_paths(20_000, 1, 2, 0.4, 1)[:, 0]
    assert (contexts[:, 0] == 0).all()
    shares = np.bincount(contexts[:, 1], minlength=3) / len(contexts)
    assert shares.tolist() == pytest.approx([0.4, 0.3, 0.3], abs=0.02)


def test_another_persistence_changes_only_the_chances() -> None:
    tables = policy_tables([quarter()], PERSISTENCE)
    assert with_persistence(tables, 0.3).transition[0].tolist() == pytest.approx([0.3, 0.35, 0.35])
    assert with_persistence(tables, 0.3).rewards is tables.rewards


def test_the_summary_measures_each_policy_against_the_mdp() -> None:
    trial = compare_policies(policy_tables([quarter()] * 4, PERSISTENCE), PERSISTENCE)
    result = summarize_policies([GamePolicies(trial, {(0.6, 0.08): trial})] * 2)

    scores = {score.name: score for score in result.policies}
    assert set(scores) == {"mdp", "genetic", "fixed", "greedy"}
    assert (scores["mdp"].mean_gap, scores["mdp"].exact_share, scores["mdp"].simulated_loss) == (0.0, 1.0, 0.0)
    for score in result.policies:
        assert score.mean_gap >= -1e-9
        assert score.simulated_loss_low <= score.simulated_loss <= score.simulated_loss_high
    assert result.games == 2
    assert result.mean_run_gap >= scores["genetic"].mean_gap - 1e-9
    assert result.grid[0].fixed_gap == scores["fixed"].mean_gap
