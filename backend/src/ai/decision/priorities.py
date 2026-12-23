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


def ahp(pairs: list[Pair], name: str = "custom") -> Priorities:
    """Turn pair comparisons into weights: the geometric mean of each row of the comparison matrix.

    A pair that is not given counts as equal (1).
    """
    matrix = {(a, b): 1.0 for a in STATS for b in STATS}
    for pair in pairs:
        if pair.a == pair.b:
            raise InvalidDataError(f"A pair compares {pair.a} with itself.")
        matrix[(pair.a, pair.b)] = pair.value
        matrix[(pair.b, pair.a)] = 1 / pair.value
    means = {a: prod(matrix[(a, b)] for b in STATS) ** (1 / len(STATS)) for a in STATS}
    weights = {a: mean / sum(means.values()) for a, mean in means.items()}
    largest = sum(sum(matrix[(a, b)] * weights[b] for b in STATS) / weights[a] for a in STATS) / len(STATS)
    ratio = max(0.0, (largest - len(STATS)) / (len(STATS) - 1) / RANDOM_INDEX)
    return Priorities(name, Weights(**weights), round(ratio, 3), consistent=ratio < MAX_CONSISTENCY_RATIO)
