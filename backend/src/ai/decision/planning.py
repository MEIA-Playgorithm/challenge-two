from dataclasses import dataclass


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
class DecisionSettings:
    off_position_fit: float
    availability_threshold: float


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
    starters: tuple[Starter, ...]
    minutes: tuple[PlayerMinutes, ...]
    objective: float
    feasible: bool
    seconds: float
    history: tuple[float, ...]


@dataclass(frozen=True)
class PlanResult:
    lock_error: str | None
    players: tuple[PlanPlayer, ...]
    plan: GamePlan | None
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
