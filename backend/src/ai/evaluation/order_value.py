"""The expected value of a substitution order, for the policy of the MDP and for 2 simple orders.

The game context changes by chance and no lineup changes it. So each value is exact and needs no simulation.
"""

from collections.abc import Callable

from ai.decision.substitution_mdp_service import QuarterProblem
from ai.decision.substitution_states import lineup_name, state_name

# Chooses the action of a state, from the block of the quarter and the actions of the state.
Order = Callable[[int, dict[str, dict]], str]


def order_value(problem: QuarterProblem, order: Order | None) -> float:
    """Return the expected value of a quarter with a balanced start. Without an order, take the best action.

    The best action is the policy of the MDP, computed here with the same Bellman equation as the decisions service.
    """
    known: dict[str, float] = {}

    def value(state: str, block: int) -> float:
        if state not in known:
            actions = problem.states[state]
            chosen = list(actions) if order is None else [order(block, actions)]
            known[state] = max(
                actions[name]["reward"]
                + sum(chance * value(after, block + 1) for after, chance in actions[name]["next"].items())
                for name in chosen
            )
        return known[state]

    return value(state_name(0, problem.budget, (), 0), 0)


def order_values(problems: list[QuarterProblem]) -> dict[str, float]:
    """Return the expected value of a game for the MDP, the fixed timeline and the greedy order."""

    def greedy(_block: int, actions: dict[str, dict]) -> str:
        return max(actions, key=lambda name: actions[name]["reward"])

    values = {"mdp": 0.0, "fixed": 0.0, "greedy": 0.0}
    for problem in problems:

        def fixed(block: int, _actions: dict[str, dict], problem: QuarterProblem = problem) -> str:
            return lineup_name(problem.timeline[block])

        values["mdp"] += order_value(problem, None)
        values["fixed"] += order_value(problem, fixed)
        values["greedy"] += order_value(problem, greedy)
    return values


def choices(problems: list[QuarterProblem]) -> tuple[int, int]:
    """Return the number of states with an action, and how many of them have 2 or more."""
    counts = [len(actions) for problem in problems for actions in problem.states.values() if actions]
    return len(counts), sum(count > 1 for count in counts)
