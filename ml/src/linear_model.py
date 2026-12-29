"""Linear regression and ridge regression: train a model on rows of numbers and predict with it."""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from pydantic import FiniteFloat
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from errors import BadRequestError

Algorithm = Literal["linear_regression", "ridge"]
RIDGE_ALPHA = 1.0


@dataclass(frozen=True)
class LinearModel:
    """A trained model, in the units of the features. It has 1 row of coefficients for each target."""

    algorithm: Algorithm
    features: list[str]
    targets: list[str]
    feature_means: list[FiniteFloat]
    intercepts: list[FiniteFloat]
    coefficients: list[list[FiniteFloat]]


def check_rows(rows: list, width: int, name: str) -> None:
    if not rows:
        raise BadRequestError(f"{name} has no rows")
    if any(len(row) != width for row in rows):
        raise BadRequestError(f"each row of {name} needs {width} values")


def train(
    algorithm: Algorithm,
    features: list[str],
    targets: list[str],
    inputs: list[list[float | None]],
    outputs: list[list[float]],
    alpha: float = RIDGE_ALPHA,
) -> LinearModel:
    if not features or not targets:
        raise BadRequestError("features and targets need at least 1 name each")
    check_rows(inputs, len(features), "inputs")
    check_rows(outputs, len(targets), "outputs")
    if len(inputs) != len(outputs):
        raise BadRequestError("inputs and outputs need the same number of rows")

    # Fill each missing input (NaN) with the mean of its feature, scale the features, then fit.
    # keep_empty_features keeps a feature with no value at all, and gives it the mean 0.
    imputer = SimpleImputer(keep_empty_features=True)
    scaler = StandardScaler()
    estimator = Ridge(alpha=alpha) if algorithm == "ridge" else LinearRegression()
    make_pipeline(imputer, scaler, estimator).fit(np.array(inputs, dtype=float), np.array(outputs, dtype=float))

    # Fold the scaler into the coefficients, so the model works on the features as they are.
    coefficients = estimator.coef_.reshape(len(targets), len(features)) / scaler.scale_
    intercepts = np.reshape(estimator.intercept_, len(targets)) - coefficients @ scaler.mean_
    return LinearModel(
        algorithm=algorithm,
        features=features,
        targets=targets,
        feature_means=imputer.statistics_.tolist(),
        intercepts=intercepts.tolist(),
        coefficients=coefficients.tolist(),
    )


def predict(model: LinearModel, inputs: list[list[float | None]]) -> list[list[float]]:
    """Return 1 list for each row, with 1 value for each target."""
    check_rows(model.coefficients, len(model.features), "coefficients")
    sizes = (len(model.feature_means), len(model.intercepts), len(model.coefficients))
    if sizes != (len(model.features), len(model.targets), len(model.targets)):
        raise BadRequestError("the sizes of the model do not match its features and targets")
    check_rows(inputs, len(model.features), "inputs")

    rows = np.array(inputs, dtype=float)
    rows = np.where(np.isnan(rows), model.feature_means, rows)
    return (rows @ np.array(model.coefficients).T + model.intercepts).tolist()
