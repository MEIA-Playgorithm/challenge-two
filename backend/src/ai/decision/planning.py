from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class RotationSettings:
    block_minutes: int
    min_rotation: int
    max_consecutive_blocks: int
    weights: dict[str, float]


@dataclass(frozen=True)
class SubstitutionSettings:
    persistence: float
    fatigue: float
    substitution_cost: float


@dataclass(frozen=True)
class PresetSettings:
    name: str
    comparisons: list[list[float]]


@dataclass(frozen=True)
class DecisionSettings:
    correlation_games: int
    off_position_fit: float
    availability_threshold: float
    presets: list[PresetSettings]


@dataclass(frozen=True)
class Criterion:
    key: str
    label: str
    hint: str
    benefit: bool


@dataclass(frozen=True)
class Preset:
    name: str
    comparisons: list[list[float]]
    weights: tuple[float, ...]
    consistency_ratio: float


@dataclass(frozen=True)
class CriteriaCorrelation:
    a: str
    b: str
    r: float


@dataclass(frozen=True)
class DecisionCriteria:
    criteria: tuple[Criterion, ...]
    presets: tuple[Preset, ...]


@dataclass(frozen=True)
class CriteriaCorrelations:
    checked: tuple[str, ...]
    games: int
    correlations: tuple[CriteriaCorrelation, ...]


@dataclass(frozen=True)
class RankedPlayer:
    player_id: str
    name: str
    position: str
    closeness: float
    rank: int
    starter: bool
    values: tuple[float, ...]
    slot: str | None
    off_position: bool
    availability: float
    can_start: bool


@dataclass(frozen=True)
class StarterCandidate:
    player_id: str
    position: str
    closeness: float
    availability: float


@dataclass(frozen=True)
class Assignment:
    slots: dict[str, str]
    objective: float


@dataclass(frozen=True)
class StartingFive:
    objective: float
    greedy_objective: float
    off_position_fit: float
    availability_threshold: float


@dataclass(frozen=True)
class Ranking:
    weights: tuple[float, ...]
    consistency_ratio: float
    consistent: bool
    lock_error: str | None
    players: tuple[RankedPlayer, ...]
    starting: StartingFive | None


@dataclass(frozen=True)
class MinutesSettings:
    """The limits of the minutes plan. They come from decision.minutes."""

    total: int
    min_player: int
    max_player: int
    min_rotation: int
    max_rotation: int
    max_tired: int
    min_starter: int
    step: int
    tired_fatigue: float


@dataclass(frozen=True)
class MinutesPlayer:
    """What the minutes planners know about one player. role is "out", "starter" or "free"."""

    player_id: str
    value: float
    tired: bool
    role: str


@dataclass(frozen=True)
class PlayerMinutes:
    player_id: str
    minutes: int


@dataclass(frozen=True)
class MinutesLimits:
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
class MinutesPlan:
    objective: float
    seconds: float
    limits_met: bool
    minutes: tuple[PlayerMinutes, ...]


@dataclass(frozen=True)
class MinutesResult:
    lock_error: str | None
    plan: MinutesPlan | None
    limits: MinutesLimits


@dataclass(frozen=True)
class SubstitutionMdpSettings:
    """The limits of the substitution order MDP. They come from substitution_mdp."""

    max_states: int
    paths: int
    seed: int


@dataclass(frozen=True)
class PolicyValue:
    policy: str
    label: str
    expected_value: float


@dataclass(frozen=True)
class SimulatedGain:
    """The mean of mdp minus fixed over the simulated context paths, and its 95% interval."""

    mean: float
    low: float
    high: float
    paths: int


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
    policies: tuple[PolicyValue, ...]
    simulated_gain: SimulatedGain
    paths: tuple[ContextPath, ...]
    fixed: tuple[tuple[str, ...], ...]
    states: int
    seconds: float


@dataclass(frozen=True)
class RestSettings:
    """The settings of the rest plan over the next games. They come from decision.rest."""

    games: int
    load_age: float
    base_weight: float


@dataclass(frozen=True)
class RestPlayer:
    """What the rest planner knows about one player. role is "out", "starter" or "free". It counts in game 0 only."""

    player_id: str
    value: float
    load_managed: bool
    role: str


@dataclass(frozen=True)
class RestGame:
    game_id: str
    date: date
    opponent_id: str
    home: bool
    back_to_back: bool
    win_chance: float
    weight: float


@dataclass(frozen=True)
class RestPlayerPlan:
    player_id: str
    name: str
    position: str
    value: float
    load_managed: bool
    reason: str | None
    plays: tuple[bool, ...]


@dataclass(frozen=True)
class RestPlanSettings:
    """The settings that the rest response shows: the rest settings and the rotation size of the minutes plan."""

    games: int
    load_age: float
    base_weight: float
    min_rotation: int
    max_rotation: int


@dataclass(frozen=True)
class RestResult:
    lock_error: str | None
    error: str | None
    games: tuple[RestGame, ...]
    players: tuple[RestPlayerPlan, ...]
    objective: float | None
    baseline_objective: float | None
    back_to_back_rests: int
    seconds: float
    settings: RestPlanSettings


@dataclass(frozen=True)
class EvaluationPlayer:
    """A ranked player with the numbers that the evaluation needs."""

    player_id: str
    name: str
    position: str
    points: float
    production: float
    plus_minus_per_48: float | None


@dataclass(frozen=True)
class EvaluationPlan:
    """A plan with its 2 scores. plan is "chosen", "default" or "equal"."""

    plan: str
    label: str
    starters: tuple[str, ...]
    minutes: tuple[PlayerMinutes, ...]
    objective: float
    margin: float
    limits_met: bool


@dataclass(frozen=True)
class EvaluationResult:
    lock_error: str | None
    error: str | None
    win_chance: float | None
    plans: tuple[EvaluationPlan, ...]
    players: tuple[EvaluationPlayer, ...]
    best_objective: str | None
    best_margin: str | None
