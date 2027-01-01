"""Send the rows of a frame to the ML service, to train a model and to predict with it."""

import numpy as np
import pandas as pd

from ai.ml_client import MlClient
from ai.training.two_stages import TWO_STAGES, fit_two_stages, predict_two_stages

# The rows that measure the push of an input on a model with 2 steps.
PUSH_ROWS = 2000


def fit(ml: MlClient, algorithm: str, features: list[str], targets: list[str], rows: pd.DataFrame) -> dict:
    """Return the model of the ML service, fit on these rows."""
    if algorithm == TWO_STAGES:
        return fit_two_stages(ml, features, targets, rows)
    return ml.train(algorithm, features, targets, rows[features].to_numpy().tolist(), rows[targets].to_numpy().tolist())


def predict(ml: MlClient, model: dict, rows: pd.DataFrame) -> np.ndarray:
    """Return 1 row of predictions for each row, with 1 column for each target of the model."""
    if model.get("algorithm") == TWO_STAGES:
        return predict_two_stages(ml, model, rows)
    return np.array(ml.predict(model, rows[model["features"]].to_numpy().tolist()))


def input_pushes(ml: MlClient, model: dict, rows: pd.DataFrame) -> np.ndarray:
    """Return how much each input moves each target (1 row for each target) when it grows by 1 standard deviation.

    A linear model gives it with its coefficients. A model with 2 steps gives the mean change over PUSH_ROWS rows.
    """
    spreads = np.nan_to_num(rows[model["features"]].std().to_numpy())
    if model.get("algorithm") != TWO_STAGES:
        return np.array(model["coefficients"]) * spreads
    sample = rows.sample(min(PUSH_ROWS, len(rows)), random_state=0)
    before = predict(ml, model, sample)
    moved = [
        predict(ml, model, sample.assign(**{feature: sample[feature] + spread})) - before
        for feature, spread in zip(model["features"], spreads, strict=True)
    ]
    return np.array([change.mean(axis=0) for change in moved]).T
