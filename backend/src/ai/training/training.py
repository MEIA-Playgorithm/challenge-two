"""The types of training: the spec of a model and the split seasons."""

from dataclasses import dataclass
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

# A classifier predicts one target, a probability. A regressor predicts one or more numbers.
Technique = Literal[
    "logistic_regression",
    "decision_tree",
    "random_forest",
    "k_nearest_neighbours",
    "linear_regression",
    "ridge",
    "lasso",
]
Dataset = Literal["game_features", "player_features", "availability_features"]


class TrainingSpec(BaseModel):
    """What to train: the name of the model, the prepared table, the target columns, the technique and its parameters.

    features: the model columns to use. Empty means every model column of the table.
    first_season and exclude_seasons narrow the train seasons. The validation and test seasons stay the same.
    """

    model_config = ConfigDict(frozen=True)

    name: Annotated[str, Field(pattern=r"^[a-z0-9_]+$")]
    data: Dataset
    target: Annotated[list[str], Field(min_length=1)]
    model: Technique
    parameters: dict[str, Any]
    features: list[str] = []
    first_season: int | None = None
    exclude_seasons: list[int] = []


@dataclass(frozen=True)
class SplitSeasons:
    """The train rows are the seasons before the validation season."""

    validation_season: int
    test_season: int
