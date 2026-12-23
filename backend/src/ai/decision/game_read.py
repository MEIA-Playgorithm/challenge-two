"""The dataclasses of the game read."""

from dataclasses import dataclass

from ai.decision.planning import PlanScore
from ai.decision.priorities import Pair, Priorities, Stat
from ai.prediction.prediction import StatLine, WinChance


@dataclass(frozen=True)
class GameAvailability:
    likely: int
    listed: int
    out: tuple[str, ...]


@dataclass(frozen=True)
class TeamLine:
    us: StatLine
    them: StatLine


@dataclass(frozen=True)
class GameReason:
    """A need of the game and its judgment, from 2 to 5."""

    need: Stat
    title: str
    detail: str
    judgment: int


@dataclass(frozen=True)
class PlanOption:
    name: str
    score: PlanScore


@dataclass(frozen=True)
class GameRead:
    game_id: str
    win: WinChance
    availability: GameAvailability
    team_line: TeamLine
    reasons: tuple[GameReason, ...]
    pairs: tuple[Pair, ...]
    priorities: Priorities
    options: tuple[PlanOption, ...]
    smallest_rotation: int | None
    production_weight: float
