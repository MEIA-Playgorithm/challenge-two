"""The learning curve of a model: its error when it learns from more and more rows. See docs/MODELS.md."""

import numpy as np
import pandas as pd

from ai.ml_client import MlClient
from ai.training.fitting import fit, predict
from ai.training.training import TrainingSpec

SEED = 42
# The numbers of train rows, about 3 times more at each step. The last point uses all the rows.
SIZES = (50, 150, 500, 1500, 5000, 15000, 50000)
# A few rows can be lucky, so each smaller size is the mean of this many random samples.
SAMPLES = 5


def learning_scores(
    ml: MlClient, spec: TrainingSpec, features: list[str], train: pd.DataFrame, validation: pd.DataFrame
) -> list[tuple[int, np.ndarray, np.ndarray]]:
    """Return for each number of rows the error on these rows and on the validation rows, with 1 value per target."""
    # Its own random draws: the other numbers of the evidence do not depend on the curve.
    random = np.random.default_rng(SEED)
    points = []
    for size in [*(size for size in SIZES if size < len(train)), len(train)]:
        samples = (
            [train]
            if size == len(train)
            else [train.iloc[random.choice(len(train), size=size, replace=False)] for _ in range(SAMPLES)]
        )
        errors = [sample_errors(ml, spec, features, sample, validation) for sample in samples]
        own, unseen = np.mean(errors, axis=0)
        points.append((size, own, unseen))
    return points


def sample_errors(
    ml: MlClient, spec: TrainingSpec, features: list[str], sample: pd.DataFrame, validation: pd.DataFrame
) -> tuple[np.ndarray, np.ndarray]:
    """Fit on the sample. Return the mean absolute error of each target on the sample and on the validation rows."""
    model = fit(ml, spec.algorithm, features, spec.targets, sample)
    own, unseen = (
        np.abs(rows[spec.targets].to_numpy() - predict(ml, model, rows)).mean(axis=0) for rows in (sample, validation)
    )
    return own, unseen
