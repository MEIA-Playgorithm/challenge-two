"""The dataclasses of the plan and of the substitution order: the settings, the request and the answers."""

from dataclasses import dataclass, field
from typing import Annotated, Literal

from pydantic import Field

from ai.decision.priorities import ProfileName, Weights

# "in" says that a player can play, although the injury report or his missed games say no.
# A player who is not in the team joins it with "in" or "starter", for example after a trade.
Lock = Literal["out", "starter", "in"]


def joining_players(locks: dict[str, Lock]) -> tuple[str, ...]:
    """Return the players that the coach wants in the team. The ones who are already in it change nothing."""
    return tuple(sorted(player_id for player_id, lock in locks.items() if lock != "out"))


@dataclass(frozen=True)
class RotationSettings:
    block_minutes: int
    max_consecutive_blocks: int
    weights: dict[str, float]
    # The mean number of starters on court in each part of a real game.
    starter_pattern: tuple[float, ...]


@dataclass(frozen=True)
class SubstitutionSettings:
    persistence: float
    substitution_cost: float
    fatigue: float
    # The value of a player who keeps the block that he has in the usual order.
    order_bonus: float


@dataclass(frozen=True)
class DecisionSettings:
    off_position_fit: float
    starter_bonus: float
    minutes_change_cost: float
    lineup_weight: float
    # The production that is worth 1 point of margin in the plan score.
    margin_weight: float


@dataclass(frozen=True)
class MinutesSettings:
    """The limits of the minutes plan. They come from decision.minutes."""

    total: int
    min_player: int
    max_player: int
    min_rotation: int
    max_tired: int
    min_starter: int
    step: int


@dataclass(frozen=True)
class PlanRequest:
    """The body of every plan route. caps is the most minutes of a player."""

    locks: dict[str, Lock] = field(default_factory=dict)
    profile: ProfileName | Weights = "balanced"
    max_rotation: Annotated[int, Field(ge=5, le=12)] = 10
    caps: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class PlanPlayer:
    player_id: str
    name: str
    position: str
    production: float
    availability: float
    predicted_minutes: float
    value_per_minute: float
    tired: bool
    can_start: bool
    # The starting-five coefficient, in points of margin. None: the model does not know him and the plan uses 0.
    lineup_coefficient: float | None = None
    # The points that he moves the margin in 48 minutes. The win chance of the plan uses it (features/player_value.py).
    margin_value: float = 0.0
    # margin_value minus the mean of the players who can play, weighted by their predicted minutes. The plan score uses it.
    margin_edge: float = 0.0


@dataclass(frozen=True)
class Starter:
    """A starter and his slot: "G", "F" or "C". He is off position when the slot differs from his position."""

    player_id: str
    slot: str


@dataclass(frozen=True)
class PlayerMinutes:
    player_id: str
    minutes: int


@dataclass(frozen=True)
class PlanLimits:
    """The limits of the minutes plan, as the response shows them."""

    total: int
    min_player: int
    max_player: int
    min_rotation: int
    max_rotation: int
    max_tired: int
    min_starter: int
    step: int


@dataclass(frozen=True)
class GamePlan:
    """minutes lists only the players who play. objective is the plan score."""

    starters: tuple[Starter, ...]
    minutes: tuple[PlayerMinutes, ...]
    objective: float
    feasible: bool
    seconds: float
    history: tuple[float | None, ...]


@dataclass(frozen=True)
class RulePlan:
    name: str
    objective: float


@dataclass(frozen=True)
class PlanResult:
    lock_error: str | None
    # The version of each model behind the predictions, by name.
    model_versions: dict[str, int]
    players: tuple[PlanPlayer, ...]
    plan: GamePlan | None
    limits: PlanLimits
    rule_plans: tuple[RulePlan, ...]


@dataclass(frozen=True)
class PlanScore:
    """The win chance of a plan. production_change and margin_change compare it with the usual rotation.

    margin_change comes from the value of the players and not from the production, so the 2 can have opposite signs.
    """

    request: PlanRequest
    result: PlanResult
    production_change: float
    margin_change: float
    win_probability: float | None


@dataclass(frozen=True)
class PlanRuns:
    mean: float
    spread: float
    feasible_share: float


@dataclass(frozen=True)
class PlanChecks:
    runs: PlanRuns


@dataclass(frozen=True)
class ContextPath:
    """The lineups of the mdp policy when the context stays the same for the whole game."""

    context: str
    lineups: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class SubstitutionsResult:
    lock_error: str | None
    error: str | None
    block_minutes: int
    blocks: int
    contexts: tuple[str, ...]
    paths: tuple[ContextPath, ...]
    expected_value: float
    states: int
    seconds: float
