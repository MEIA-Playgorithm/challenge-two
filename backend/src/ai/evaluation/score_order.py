"""The substitution order of the last quarter with the score difference in the state, to win and not to produce.

The margin moves by chance in each block. A lineup adds its production to the margin, with the weight that the game
result model gives to production. So a policy can react to the score, and its value is a win chance.
"""

from dataclasses import dataclass

import numpy as np

from ai.decision.substitution_mdp_service import QuarterProblem
from ai.decision.substitution_states import lineup_name, state_name

# How the margin of 7,053 games from 2019-20 to 2024-25 moves in 4 minutes: its spread in points, and the share of the
# lead that stays. scripts/study_game_data.py measures both.
MARGIN_SPREAD = 5.0
LEAD_KEPT = 0.97
MARGINS = np.arange(-60, 61)
BALANCED = 0


@dataclass(frozen=True)
class ScoreOrder:
    """The win chance of each policy by the margin at the start of the quarter.

    best reacts to the score. fixed is the order of the plan. worst does the most harm with the same minutes.
    production is the policy that ignores the score and takes the most production.
    """

    best: dict[int, float]
    production: dict[int, float]
    fixed: dict[int, float]
    worst: dict[int, float]


def margin_chances() -> np.ndarray:
    """Return the chance of each next margin (column) from each margin (row), without the push of the lineup."""
    distance = MARGINS[None, :] - LEAD_KEPT * MARGINS[:, None]
    chances = np.exp(-0.5 * (distance / MARGIN_SPREAD) ** 2)
    return chances / chances.sum(axis=1, keepdims=True)


def score_order(problem: QuarterProblem, weight: float, starts: tuple[int, ...]) -> ScoreOrder:
    """Return the policies of the last quarter. weight is the points of margin of 1 unit of production."""
    blocks = len(problem.timeline)
    root = state_name(0, problem.budget, (), BALANCED)
    layers = [{root}]
    for _ in range(blocks - 1):
        layers.append({after for state in layers[-1] for after in next_states(problem, state)})
    mean = float(np.mean([action["reward"] for layer in layers for action in actions_of(problem, layer)]))

    chances = margin_chances()
    end = np.where(MARGINS > 0, 1.0, np.where(MARGINS == 0, 0.5, 0.0))
    wins = {"best": {}, "production": {}, "fixed": {}, "worst": {}}
    produced: dict[str, float] = {}
    for block in reversed(range(blocks)):
        planned = lineup_name(problem.timeline[block])
        for state in layers[block]:
            names = list(problem.states[state])
            rewards = [problem.states[state][name]["reward"] for name in names]
            after = next_states(problem, state)
            totals = [
                reward + (produced[state_after] if state_after else 0.0)
                for reward, state_after in zip(rewards, after or [None] * len(names), strict=True)
            ]
            chosen = {
                "production": int(np.argmax(totals)),
                "fixed": names.index(planned) if planned in names else 0,
            }
            produced[state] = max(totals)
            for policy, values in wins.items():
                options = np.array(
                    [
                        pushed(chances @ (values[after[i]] if after else end), weight * (reward - mean))
                        for i, reward in enumerate(rewards)
                    ]
                )
                if policy == "best":
                    values[state] = options.max(axis=0)
                elif policy == "worst":
                    values[state] = options.min(axis=0)
                else:
                    values[state] = options[chosen[policy]]
    rows = {margin: int(np.flatnonzero(margin == MARGINS)[0]) for margin in starts}
    return ScoreOrder(
        **{
            policy: {margin: float(values[root][row]) for margin, row in rows.items()}
            for policy, values in wins.items()
        }
    )


def actions_of(problem: QuarterProblem, layer: set[str]) -> list[dict]:
    return [action for state in layer for action in problem.states[state].values()]


def next_states(problem: QuarterProblem, state: str) -> list[str]:
    """Return the next state of each action with a balanced context, or nothing in the last block."""
    return [name for action in problem.states[state].values() for name in action["next"] if name.endswith("balanced")]


def pushed(chances: np.ndarray, points: float) -> np.ndarray:
    """Return the win chance of each margin when the lineup moves the margin by these points."""
    return np.interp(MARGINS + points / LEAD_KEPT, MARGINS, chances)
