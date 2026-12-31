"""The player model in 2 steps: first the minutes, then the statistics from the minutes. See docs/MODELS.md.

Both steps are a ridge of the ML service. The first one predicts the minutes. The second one reads the predicted
minutes times the statistics for each minute, so 1 more minute is worth more for a player who scores a lot.
"""

import numpy as np
import pandas as pd

from ai.ml_client import MlClient
from features.expected_rotation import MINUTES_INPUTS, RATE_INPUTS

TWO_STAGES = "two_stage_ridge"
MINUTES = "minutes"
# The unit of the minutes squared.
SQUARE_UNIT = 30


def fit_two_stages(ml: MlClient, features: list[str], targets: list[str], rows: pd.DataFrame) -> dict:
    """Return the 2 models of the ML service in 1 model."""
    first = [feature for feature in features if feature not in RATE_INPUTS]
    minutes_model = _fit(ml, rows[first], rows[[MINUTES]])
    inputs = statistics_inputs(rows[features], _predict(ml, minutes_model, rows)[:, 0])
    statistics_model = _fit(ml, inputs, rows[[target for target in targets if target != MINUTES]])
    return {
        "algorithm": TWO_STAGES,
        "features": features,
        "targets": targets,
        "minutes_model": minutes_model,
        "statistics_model": statistics_model,
    }


def predict_two_stages(ml: MlClient, model: dict, rows: pd.DataFrame) -> np.ndarray:
    """Return 1 row of predictions for each row, with 1 column for each target of the model."""
    minutes = _predict(ml, model["minutes_model"], rows)
    statistics = _predict(ml, model["statistics_model"], statistics_inputs(rows[model["features"]], minutes[:, 0]))
    names = [*model["statistics_model"]["targets"], MINUTES]
    order = [names.index(target) for target in model["targets"]]
    return np.hstack([statistics, minutes])[:, order]


def statistics_inputs(rows: pd.DataFrame, minutes: np.ndarray) -> pd.DataFrame:
    """Return the inputs of the second step: the general inputs, the predicted minutes, and the minutes times each rate."""
    minutes = np.maximum(minutes, 0.0)
    general = rows[[column for column in rows if column not in MINUTES_INPUTS and column not in RATE_INPUTS]]
    products = {f"minutes_x_{name}": minutes * rate for name, rate in rates(rows).items()}
    return general.assign(predicted_minutes=minutes, predicted_minutes_squared=minutes**2 / SQUARE_UNIT, **products)


def rates(rows: pd.DataFrame) -> dict[str, np.ndarray]:
    """Return the statistics for each minute: each decayed average divided by the minutes of the same decay."""
    found = {}
    for column in rows:
        stat, _, decay = str(column).rpartition("_decay")
        if stat and stat != MINUTES and f"{MINUTES}_decay{decay}" in rows:
            found[f"{column}_rate"] = (rows[column] / rows[f"{MINUTES}_decay{decay}"].clip(lower=1)).to_numpy(float)
    return found | {name: rows[name].to_numpy(float) for name in RATE_INPUTS if name in rows}


def _fit(ml: MlClient, inputs: pd.DataFrame, outputs: pd.DataFrame) -> dict:
    return ml.train(
        "ridge", list(inputs), list(outputs), inputs.to_numpy(float).tolist(), outputs.to_numpy(float).tolist()
    )


def _predict(ml: MlClient, model: dict, rows: pd.DataFrame) -> np.ndarray:
    return np.array(ml.predict(model, rows[model["features"]].to_numpy(float).tolist()))
