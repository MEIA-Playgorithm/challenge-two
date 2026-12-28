"""The evidence of a model version: 1 entry for each target. See docs/MODELS.md."""

from dataclasses import dataclass

from ai.training.leakage import Check
from ai.training.outcome import Outcome


@dataclass(frozen=True)
class Baseline:
    """The error of a simple rule. gap_interval is the 95% interval of the model error minus the rule error."""

    name: str
    mae: float
    gap_interval: tuple[float, float]


@dataclass(frozen=True)
class AlgorithmScore:
    algorithm: str
    fold_a: float
    fold_b: float
    mean: float


@dataclass(frozen=True)
class AblationScore:
    group: str
    score: float


@dataclass(frozen=True)
class LearningPoint:
    """The errors of a model that learned from this many rows: on these rows, and on the validation rows."""

    rows: int
    train: float
    validation: float


@dataclass(frozen=True)
class Coefficient:
    feature: str
    value: float


@dataclass(frozen=True)
class Residual:
    predicted: float
    residual: float


@dataclass(frozen=True)
class Forward:
    """The errors on the season after the test season. winner_right is None for a target other than home_margin."""

    season: int
    rows: int
    mae: float
    winner_right: float | None
    baselines: list[Baseline]


@dataclass(frozen=True)
class Evidence:
    target: str
    baselines: list[Baseline]
    algorithms: list[AlgorithmScore]
    ablation: list[AblationScore]
    learning_curve: list[LearningPoint]
    coefficients: list[Coefficient]
    leakage: list[Check]
    residuals: list[Residual]
    forward: Forward | None
    outcome: Outcome | None
