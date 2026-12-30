"""The dataclasses of the last quarter: when the starters can rest."""

from dataclasses import dataclass
from typing import Literal

# How much win chance the coach gives up for the rest of his starters.
Risk = Literal["careful", "normal", "bold"]


@dataclass(frozen=True)
class ClosingStep:
    """How the lead moves in 2 minutes. scripts/study_closing.py learns it from real games.

    lead_change is the share of the lead that changes, and strength_change the points for each point of the predicted
    margin. noise holds the chance of each size of the random move, with the same chance on both sides of 0.
    """

    lead_change: float
    strength_change: float
    usual_starters: float
    noise: dict[int, float]


@dataclass(frozen=True)
class ClosingProof:
    """The rule on the real games of the test season.

    turned counts the teams whose result changed after the first time that the rule said rest. starter_minutes_after are
    the minutes that their coaches still gave to the starters, added over the 5 of them. The last 2 values compare the
    rule with real coaches over all the games.
    """

    team_games: int
    turned: int
    starter_minutes_after: float
    starter_minutes_saved: float
    win_chance_lost: float


@dataclass(frozen=True)
class ClosingEvidence:
    season: str
    calibration_error: float
    rules: dict[Risk, ClosingProof]


@dataclass(frozen=True)
class RestLimits:
    """The starters rest with a lead of ahead points or more, and with a deficit of behind or more. None: never."""

    ahead: int | None
    behind: int | None

    def rests(self, lead: int) -> bool:
        return (self.ahead is not None and lead >= self.ahead) or (self.behind is not None and -lead >= self.behind)


@dataclass(frozen=True)
class ClosingModel:
    """The file evidence/closing_model.json. The rows of coach_starters are the steps and the columns the leads.

    limits holds the rule of each step for 2 equal teams. The test on real games uses it.
    """

    starter_points: float
    steps: tuple[ClosingStep, ...]
    prices: dict[Risk, float]
    coach_starters: tuple[tuple[float, ...], ...]
    limits: dict[Risk, tuple[RestLimits, ...]]
    proof: ClosingEvidence


@dataclass(frozen=True)
class RealQuarter:
    """A real last quarter of a team: the lead every 2 minutes, with the last one at the end, and its starters on court."""

    leads: tuple[int, ...]
    starters: tuple[int, ...]
    won: bool


@dataclass(frozen=True)
class PastQuarter:
    """A game of the team before this one. rest_step is the first step where the rule says rest, or None.

    starter_minutes_after are the minutes that the starters still played from there, added over the 5 of them.
    """

    game_id: str
    leads: tuple[int, ...]
    starters: tuple[int, ...]
    won: bool
    rest_step: int | None
    starter_minutes_after: int
    turned: bool


@dataclass(frozen=True)
class ClosingMoment:
    """The advice with these minutes left. Each list has 1 value for each lead of ClosingPlan.leads.

    play and rest are the win chances when the starters play or rest for the next 2 minutes, and the rule decides
    later. coach is the mean number of starters that real coaches had on court.
    """

    minutes_left: int
    usual_starters: float
    limits: RestLimits
    rests: tuple[bool, ...]
    play: tuple[float, ...]
    rest: tuple[float, ...]
    coach: tuple[float, ...]


@dataclass(frozen=True)
class ClosingPlan:
    """margin is the predicted margin of the game. price is the win chance for 1 minute of rest of 1 starter."""

    risk: Risk
    price: float
    margin: float
    leads: tuple[int, ...]
    moments: tuple[ClosingMoment, ...]
    past: tuple[PastQuarter, ...]
    proof: ClosingProof
    season: str
    calibration_error: float
    states: int
