"""Send the rows of a frame to the ML service, to train a model and to predict with it."""

import numpy as np
import pandas as pd

from ai.ml_client import MlClient


def fit(ml: MlClient, algorithm: str, features: list[str], targets: list[str], rows: pd.DataFrame) -> dict:
    """Return the model of the ML service, fit on these rows."""
    return ml.train(algorithm, features, targets, rows[features].to_numpy().tolist(), rows[targets].to_numpy().tolist())


def predict(ml: MlClient, model: dict, rows: pd.DataFrame) -> np.ndarray:
    """Return 1 row of predictions for each row, with 1 column for each target of the model."""
    return np.array(ml.predict(model, rows[model["features"]].to_numpy().tolist()))
