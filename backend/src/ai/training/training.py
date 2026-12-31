"""The types of training: the spec of a model, the split seasons and a saved model version."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

Algorithm = Literal["linear_regression", "ridge"]
# A minutes ridge, then a ridge of the statistics (two_stages.py).
PlayerAlgorithm = Literal["two_stage_ridge"]
ReportAlgorithm = Literal["win_classifier", "play_classifier", "player_comparison", "lineup_comparison", "k_means"]
Dataset = Literal["game_features", "player_features", "player_games"]


@dataclass(frozen=True)
class TrainingSpec:
    """What to train. It comes from training.models of config.yaml.

    data is the feature table. features are the model columns to use: empty means every model column of the table.
    first_season is the first season of the train rows. For the evidence: baselines holds for each target the name and
    the column of its simple rule, and ablation holds the feature groups by name.
    """

    name: str
    data: Dataset
    algorithm: Algorithm | PlayerAlgorithm | ReportAlgorithm
    targets: list[str]
    first_season: int
    baselines: dict[str, dict[str, str]]
    ablation: dict[str, list[str]]
    features: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SplitSeasons:
    """The train rows are the seasons before the validation season."""

    validation_season: int
    test_season: int


@dataclass(frozen=True)
class ModelVersion:
    """One row of the table model_versions. The repository sets version, created_at and active when it saves it.

    rows: the number of rows of train, validation, final (train + validation) and test.
    validation: the scores of the model fit on the train rows. test: the scores of the saved model.
    residual_std: the standard deviation of the validation errors of each target.
    model: the answer of the ML service, the model fit on the train and validation rows.
    evidence: 1 entry for each target (ai.training.evidence.Evidence), as saved in the database.
    """

    name: str
    data: str
    algorithm: str
    features: list[str]
    targets: list[str]
    first_season: int
    validation_season: int
    test_season: int
    rows: dict[str, int]
    validation: dict[str, float]
    test: dict[str, float]
    residual_std: dict[str, float]
    model: dict
    version: int = 0
    created_at: datetime | None = None
    active: bool = False
    evidence: list[dict] = field(default_factory=list)
