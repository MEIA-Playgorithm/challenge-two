"""The dataclasses of the plan of the next games: the settings, the request and the answer."""

from dataclasses import dataclass, field
from datetime import date
from typing import Annotated

from pydantic import Field

from ai.decision.planning import Lock, PlayerMinutes
from ai.decision.priorities import ProfileName, Weights


@dataclass(frozen=True)
class NextGamesSettings:
    """efforts holds the most minutes of a player in a game of each effort, from the lightest to the hardest."""

    efforts: dict[str, int]
    budget_per_game: int
    back_to_back_budget: int
    load_management_age: int


@dataclass(frozen=True)
class HorizonRequest:
    """The goal is to win at least target of the next games. The other fields apply to the first game only."""

    games: Annotated[int, Field(ge=1, le=5)]
    target: Annotated[int, Field(ge=1)]
    locks: dict[str, Lock] = field(default_factory=dict)
    profile: ProfileName | Weights = "balanced"
    max_rotation: Annotated[int, Field(ge=5, le=12)] = 10


@dataclass(frozen=True)
class HorizonGame:
    """win_chance is the model before any plan. swing is what the result of the game changes in the chance of the goal."""

    game_id: str
    date: date
    opponent_id: str
    home: bool
    back_to_back: bool
    win_chance: float
    # The win chance with the plan of each effort, or None when the effort has no possible plan.
    effort_chances: dict[str, float | None]
    swing: float


@dataclass(frozen=True)
class HorizonPlayer:
    player_id: str
    name: str
    load_managed: str | None


@dataclass(frozen=True)
class StrategyGame:
    """resting lists the players with many predicted minutes who do not play because of load management."""

    game_id: str
    effort: str
    win_probability: float
    minutes: tuple[PlayerMinutes, ...]
    resting: tuple[str, ...]


@dataclass(frozen=True)
class PolicyStep:
    """The effort of a game when the team has this number of wins before it."""

    game_id: str
    wins: int
    effort: str


@dataclass(frozen=True)
class HorizonStrategy:
    name: str
    games: tuple[StrategyGame, ...]
    expected_wins: float
    target_probability: float
    policy: tuple[PolicyStep, ...]


@dataclass(frozen=True)
class HorizonPlan:
    """caps holds the most minutes of each player in the first game: the effort of the MDP, or 0 for a resting player."""

    games: tuple[HorizonGame, ...]
    players: tuple[HorizonPlayer, ...]
    budget: int
    back_to_back_budget: int
    target: int
    strategies: tuple[HorizonStrategy, ...]
    caps: dict[str, int]
    states: int
