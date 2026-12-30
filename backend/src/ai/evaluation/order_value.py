"""The expected value of a substitution order, for the policy of the MDP and for 2 simple orders."""

import numpy as np

from ai.decision.substitution_mdp_service import QuarterProblem
from ai.evaluation.policy_tables import PolicyTables, best_policy, expected_values, greedy_policy, policy_tables


def simple_policies(tables: PolicyTables) -> dict[str, np.ndarray]:
    """Return the policy of the MDP, the fixed timeline of the plan and the greedy order."""
    return {"mdp": best_policy(tables), "fixed": tables.fixed, "greedy": greedy_policy(tables)}


def order_values(problems: list[QuarterProblem], persistence: float) -> dict[str, float]:
    """Return the expected value of a game for each simple policy, with a balanced start of each quarter."""
    tables = policy_tables(problems, persistence)
    policies = simple_policies(tables)
    values = expected_values(tables, np.array(list(policies.values())))
    return dict(zip(policies, values.tolist(), strict=True))


def choices(problems: list[QuarterProblem]) -> tuple[int, int]:
    """Return the number of states with an action, and how many of them have 2 or more."""
    counts = [len(actions) for problem in problems for actions in problem.states.values() if actions]
    return len(counts), sum(count > 1 for count in counts)
