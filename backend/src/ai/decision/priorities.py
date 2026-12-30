"""The coach priorities: the weights of points, rebounds and assists. They are choices of the coach, not an algorithm.

The fixed profiles and the pair comparisons of the AHP (analytic hierarchy process).
"""

from dataclasses import dataclass
from math import prod
from typing import Annotated, Literal

from pydantic import Field

from errors import InvalidDataError

Stat = Literal["points", "rebounds", "assists"]
ProfileName = Literal["scoring", "rebounding", "balanced", "playmaking"]
STATS: tuple[Stat, ...] = ("points", "rebounds", "assists")
# The random consistency index of a 3 x 3 matrix.
RANDOM_INDEX = 0.58
MAX_CONSISTENCY_RATIO = 0.1
# A judgment goes from 1/9 to 9. The margin allows for rounding.
JUDGMENT = Field(ge=1 / 9 - 1e-9, le=9 + 1e-9)


@dataclass(frozen=True)
class Weights:
    points: Annotated[float, Field(ge=0)]
    rebounds: Annotated[float, Field(ge=0)]
    assists: Annotated[float, Field(ge=0)]


@dataclass(frozen=True)
class Priorities:
    """cr is the consistency ratio of the judgments."""

    name: str
    weights: Weights
    cr: float
    consistent: bool


@dataclass(frozen=True)
class Pair:
    """Stat a is value times as important as stat b."""

    a: Stat
    b: Stat
    value: Annotated[float, JUDGMENT]


PROFILES: dict[ProfileName, Weights] = {
    "balanced": Weights(1 / 3, 1 / 3, 1 / 3),
    "scoring": Weights(0.54, 0.16, 0.3),
    "rebounding": Weights(0.2, 0.6, 0.2),
    "playmaking": Weights(0.2, 0.2, 0.6),
}


def profiles() -> list[Priorities]:
    return [Priorities(name, weights, 0.0, consistent=True) for name, weights in PROFILES.items()]


def priority_weights(weights: dict[str, float], profile: ProfileName | Weights) -> dict[str, float]:
    """Return the production weights under a profile: each stat times 3 x its priority.

    Equal priorities give the standard weights.
    """
    priority = profile if isinstance(profile, Weights) else PROFILES[profile]
    return {
        "points": weights["points"] * 3 * priority.points,
        "rebounds_total": weights["rebounds_total"] * 3 * priority.rebounds,
        "assists": weights["assists"] * 3 * priority.assists,
    }


def pair_weights(names: tuple[str, ...], pairs: list[tuple[str, str, float]]) -> tuple[dict[str, float], float]:
    """Return the AHP weights and the consistency ratio: the geometric mean of each row of the comparison matrix.

    names holds 3 things to compare. A pair (a, b, value) says that a is value times as important as b. A pair that is
    not given counts as equal (1).
    """
    matrix = {(a, b): 1.0 for a in names for b in names}
    for a, b, value in pairs:
        if a == b:
            raise InvalidDataError(f"A pair compares {a} with itself.")
        matrix[(a, b)] = value
        matrix[(b, a)] = 1 / value
    means = {a: prod(matrix[(a, b)] for b in names) ** (1 / len(names)) for a in names}
    weights = {a: mean / sum(means.values()) for a, mean in means.items()}
    largest = sum(sum(matrix[(a, b)] * weights[b] for b in names) / weights[a] for a in names) / len(names)
    return weights, max(0.0, (largest - len(names)) / (len(names) - 1) / RANDOM_INDEX)


def ahp(pairs: list[Pair], name: str = "custom") -> Priorities:
    """Turn pair comparisons of the 3 stats into the weights of the plan."""
    weights, ratio = pair_weights(STATS, [(pair.a, pair.b, pair.value) for pair in pairs])
    return Priorities(name, Weights(**weights), round(ratio, 3), consistent=ratio < MAX_CONSISTENCY_RATIO)
