"""The scores of a regression."""

import numpy as np


def score(targets: list[str], actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    """Return mae, rmse and r2 of each target, and mean_mae. Both arrays have one row per case, one column per target.

    r2 is 0 for a target with the same value in every row.
    """
    scores = {}
    for column, target in enumerate(targets):
        values = actual[:, column]
        errors = values - predicted[:, column]
        spread = ((values - values.mean()) ** 2).sum()
        scores[f"mae_{target}"] = float(np.abs(errors).mean())
        scores[f"rmse_{target}"] = float(np.sqrt((errors**2).mean()))
        scores[f"r2_{target}"] = float(1 - (errors**2).sum() / spread) if spread else 0.0
    scores["mean_mae"] = sum(scores[f"mae_{target}"] for target in targets) / len(targets)
    return scores
