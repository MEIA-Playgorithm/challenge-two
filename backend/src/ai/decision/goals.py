"""The dataclasses of the goals of the coach: win tonight, rest the key players or play the young ones."""

from dataclasses import dataclass, field
from typing import Annotated, Literal

from ai.decision.planning import Lock, PlanScore
from ai.decision.priorities import JUDGMENT, ProfileName, Weights

Goal = Literal["win", "rest", "young"]
GOALS: tuple[Goal, ...] = ("win", "rest", "young")


@dataclass(frozen=True)
class GoalPair:
    """The step from the worst to the best plan in goal a is value times as important as the same step in goal b."""

    a: Goal
    b: Goal
    value: Annotated[float, JUDGMENT]


@dataclass(frozen=True)
class GoalsRequest:
    pairs: list[GoalPair] = field(default_factory=list)
    locks: dict[str, Lock] = field(default_factory=dict)
    profile: ProfileName | Weights = "balanced"


@dataclass(frozen=True)
class GoalMeasures:
    """What a plan gives in each goal: the win chance, the minutes of the key players and those of the young players."""

    win: float
    key_minutes: int
    young_minutes: int


@dataclass(frozen=True)
class GoalPlan:
    """A plan that the coach can choose. points is its score with the weights of the coach, from 0 to 1.

    beaten_by names a plan that is at least as good in every goal and better in 1, or None.
    """

    name: str
    score: PlanScore
    measures: GoalMeasures
    points: float
    beaten_by: str | None


@dataclass(frozen=True)
class GoalsResult:
    """The plans go from the best to the worst for the coach. worst and best hold the ends of each goal."""

    weights: dict[Goal, float]
    cr: float
    consistent: bool
    key_players: tuple[str, ...]
    young_players: tuple[str, ...]
    worst: GoalMeasures
    best: GoalMeasures
    plans: tuple[GoalPlan, ...]
