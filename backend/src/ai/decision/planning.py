from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class RotationSettings:
    block_minutes: int
    max_consecutive_blocks: int
    weights: dict[str, float]


@dataclass(frozen=True)
class SubstitutionSettings:
    persistence: float
    fatigue: float
    substitution_cost: float


@dataclass(frozen=True)
class PresetSettings:
    """An AHP pair matrix with a name. It comes from decision.presets."""

    name: str
    comparisons: list[list[float]]


@dataclass(frozen=True)
class DecisionSettings:
    off_position_fit: float
    availability_threshold: float
    correlation_games: int
    presets: list[PresetSettings]


@dataclass(frozen=True)
class GeneticAlgorithmSettings:
    """The settings of the genetic algorithm. They come from decision.genetic_algorithm and go to the service as they are."""

    population: int
    generations: int
    tournament: int
    elites: int
    mutation_rate: float
    penalty: float
    seed: int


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
class DecisionCriteria:
    criteria: tuple[Criterion, ...]
    presets: tuple[Preset, ...]


@dataclass(frozen=True)
class CriteriaCorrelation:
    a: str
    b: str
    r: float


@dataclass(frozen=True)
class CriteriaCorrelations:
    checked: tuple[str, ...]
    games: int
    correlations: tuple[CriteriaCorrelation, ...]


@dataclass(frozen=True)
class RankedPlayer:
    """A player with the raw value of each criterion and his TOPSIS closeness (1 is the ideal player)."""

    player_id: str
    name: str
    position: str
    closeness: float
    rank: int
    values: tuple[float, ...]
    availability: float


@dataclass(frozen=True)
class Ranking:
    weights: tuple[float, ...]
    consistency_ratio: float
    consistent: bool
    players: tuple[RankedPlayer, ...]


@dataclass(frozen=True)
class PlanPlayer:
    player_id: str
    name: str
    position: str
    production: float
    availability: float
    closeness: float
    predicted_minutes: float
    value_per_minute: float
    tired: bool
    can_start: bool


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
class GamePlan:
    """A plan of the starting five and the minutes. method is "linear_program" or "genetic_algorithm"."""

    method: str
    starters: tuple[Starter, ...]
    minutes: tuple[PlayerMinutes, ...]
    objective: float
    feasible: bool
    seconds: float
    history: tuple[float, ...]


@dataclass(frozen=True)
class PlanWeights:
    """The AHP weights of the criteria that the plan used, and their consistency."""

    weights: tuple[float, ...]
    consistency_ratio: float
    consistent: bool


@dataclass(frozen=True)
class PlanResult:
    """The plan in use is the exact plan of the linear program. The genetic algorithm solves the same problem.

    gap is (exact objective - genetic objective) / exact objective, when both plans meet the limits.
    """

    lock_error: str | None
    error: str | None
    players: tuple[PlanPlayer, ...]
    plan: GamePlan | None
    genetic_algorithm: GamePlan | None
    gap: float | None
    weights: PlanWeights
    limits: MinutesLimits


@dataclass(frozen=True)
class SubstitutionMdpSettings:
    """The limit of the substitution order MDP. It comes from substitution_mdp."""

    max_states: int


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
