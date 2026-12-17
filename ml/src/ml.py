"""Train and predict. The techniques, the split and the metrics."""

from dataclasses import dataclass, field
from typing import Literal

import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Lasso, LinearRegression, LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    log_loss,
    mean_absolute_error,
    r2_score,
    roc_auc_score,
    root_mean_squared_error,
)
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from db import read_frame
from errors import BadRequestError
from settings import DatabaseSettings

Technique = Literal[
    "logistic_regression",
    "decision_tree",
    "random_forest",
    "k_nearest_neighbours",
    "linear_regression",
    "ridge",
    "lasso",
]
SCALED = ["logistic_regression", "k_nearest_neighbours", "linear_regression", "ridge", "lasso"]


@dataclass(frozen=True)
class Split:
    """The split of the rows by a column, usually the season.

    The train rows are below the validation value, from first on, without the excluded values. The final model is
    fitted on the train and validation rows together before it is scored on the test rows.
    """

    column: str
    validation: float
    test: float
    first: float | None = None
    exclude: list[float] = field(default_factory=list)


@dataclass(frozen=True)
class ModelSummary:
    name: str
    table: str
    features: list[str]
    target: list[str]
    technique: Technique
    parameters: dict
    task: str
    split: Split
    rows: dict[str, int]
    validation: dict[str, float]
    test: dict[str, float]
    # The standard deviation of the validation errors of each target. Empty for a classifier.
    residual_std: dict[str, float] = field(default_factory=dict)
    # The coefficients of a linear technique for each target, in the units of the features, with the intercept.
    # A missing feature counts as its train mean. Empty for the other techniques.
    coefficients: dict[str, dict[str, float]] = field(default_factory=dict)
    # The train mean of each feature of the final model. The imputer fills a missing value with it.
    feature_means: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class Prediction:
    name: str
    technique: Technique
    target: list[str]
    predictions: list[list[float]]


def read_splits(
    database: DatabaseSettings, table: str, features: list[str], target: list[str], split: Split
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return the train, validation and test rows. Read only the named columns and the rows up to the test value."""
    columns = list(dict.fromkeys([*features, *target, split.column]))
    rows = read_frame(database, table, columns, split.column, split.test).dropna(subset=target)
    values = rows[split.column]
    train = rows[
        (values < split.validation)
        & (values >= (split.first if split.first is not None else values.min()))
        & ~values.isin(split.exclude)
    ]
    validation = rows[rows[split.column] == split.validation]
    test = rows[rows[split.column] == split.test]
    return train, validation, test


def choose_task(technique: Technique, target: pd.DataFrame) -> str:
    """Return the task of a technique. The target decides it for the techniques that do both."""
    binary = target.shape[1] == 1 and bool(target.iloc[:, 0].isin([0, 1]).all())
    if technique == "logistic_regression" and not binary:
        raise BadRequestError("logistic_regression needs one target column that holds only 0 and 1")
    if technique in ["linear_regression", "ridge", "lasso"]:
        return "regression"
    return "classification" if binary else "regression"


def fit(technique: Technique, parameters: dict, task: str, features: pd.DataFrame, target: pd.DataFrame) -> Pipeline:
    """Fit a pipeline on the rows: a mean imputer, a standard scaler for the scaled techniques, then the estimator."""
    classification = task == "classification"
    match technique:
        case "logistic_regression":
            estimator = LogisticRegression(**parameters)
        case "decision_tree":
            estimator = (DecisionTreeClassifier if classification else DecisionTreeRegressor)(**parameters)
        case "random_forest":
            estimator = (RandomForestClassifier if classification else RandomForestRegressor)(**parameters)
        case "k_nearest_neighbours":
            estimator = (KNeighborsClassifier if classification else KNeighborsRegressor)(**parameters)
        case "linear_regression":
            estimator = LinearRegression(**parameters)
        case "ridge":
            estimator = Ridge(**parameters)
        case "lasso":
            estimator = Lasso(**parameters)
    steps = [SimpleImputer(), StandardScaler(), estimator] if technique in SCALED else [SimpleImputer(), estimator]
    # One target column goes in as a flat column. Several columns go in as a table.
    y = target.iloc[:, 0] if target.shape[1] == 1 else target
    return make_pipeline(*steps).fit(features, y.astype(int) if classification else y)


def predict_values(pipeline: Pipeline, task: str, features: pd.DataFrame) -> list[list[float]]:
    """Return one list for each row. A classifier gives the chance of class 1. A regressor gives one value per target."""
    if task == "classification":
        return pipeline.predict_proba(features)[:, 1].reshape(-1, 1).tolist()
    return pipeline.predict(features).reshape(len(features), -1).tolist()


def score(pipeline: Pipeline, task: str, features: pd.DataFrame, target: pd.DataFrame) -> dict[str, float]:
    """Return 4 scores for a classifier. Return the mean MAE and 3 scores for each target for a regressor."""
    predicted = pd.DataFrame(predict_values(pipeline, task, features), index=target.index)
    if task == "classification":
        y = target.iloc[:, 0].astype(int)
        chance = predicted[0]
        return {
            "log_loss": float(log_loss(y, chance, labels=[0, 1])),
            "accuracy": float(accuracy_score(y, chance >= 0.5)),
            "brier_score": float(brier_score_loss(y, chance)),
            "roc_auc": float(roc_auc_score(y, chance)),
        }
    metrics = {}
    for position, name in enumerate(target.columns):
        metrics[f"mae_{name}"] = float(mean_absolute_error(target[name], predicted[position]))
        metrics[f"rmse_{name}"] = float(root_mean_squared_error(target[name], predicted[position]))
        metrics[f"r2_{name}"] = float(r2_score(target[name], predicted[position]))
    maes = [value for key, value in metrics.items() if key.startswith("mae_")]
    return {"mean_mae": sum(maes) / len(maes), **metrics}


def residual_std(pipeline: Pipeline, task: str, features: pd.DataFrame, target: pd.DataFrame) -> dict[str, float]:
    """Return the standard deviation of the errors of each target of a regressor."""
    if task == "classification" or target.empty:
        return {}
    predicted = pd.DataFrame(predict_values(pipeline, task, features), index=target.index, columns=target.columns)
    return {name: float((target[name] - predicted[name]).std()) for name in target.columns}


def coefficients(pipeline: Pipeline, technique: Technique, features: list[str], target: list[str]) -> dict:
    """Return the coefficients of a linear pipeline in the units of the features: the scaler is folded in."""
    if technique not in ["logistic_regression", "linear_regression", "ridge", "lasso"]:
        return {}
    scaler = pipeline.named_steps["standardscaler"]
    estimator = pipeline.steps[-1][1]
    weights = estimator.coef_.reshape(len(target), len(features)) / scaler.scale_
    intercepts = estimator.intercept_.reshape(-1) - weights @ scaler.mean_
    return {
        name: {"intercept": float(intercepts[position])}
        | {feature: float(weight) for feature, weight in zip(features, weights[position], strict=True)}
        for position, name in enumerate(target)
    }


def train(
    database: DatabaseSettings,
    name: str,
    table: str,
    features: list[str],
    target: list[str],
    technique: Technique,
    parameters: dict,
    split: Split,
) -> tuple[ModelSummary, Pipeline]:
    """Fit the technique on the train rows and score it on the validation rows.

    Then fit it again on the train and validation rows together, score that final model on the test rows and return it.
    """
    train_rows, validation, test = read_splits(database, table, features, target, split)
    task = choose_task(technique, train_rows[target])
    pipeline = fit(technique, parameters, task, train_rows[features], train_rows[target])
    validation_scores = score(pipeline, task, validation[features], validation[target])
    errors = residual_std(pipeline, task, validation[features], validation[target])
    final_rows = pd.concat([train_rows, validation])
    pipeline = fit(technique, parameters, task, final_rows[features], final_rows[target])
    summary = ModelSummary(
        name=name,
        table=table,
        features=features,
        target=target,
        technique=technique,
        parameters=parameters,
        task=task,
        split=split,
        rows={"train": len(train_rows), "validation": len(validation), "final": len(final_rows), "test": len(test)},
        validation=validation_scores,
        test=score(pipeline, task, test[features], test[target]),
        residual_std=errors,
        coefficients=coefficients(pipeline, technique, features, target),
        feature_means=dict(zip(features, pipeline.named_steps["simpleimputer"].statistics_.tolist(), strict=True)),
    )
    return summary, pipeline


def predict(summary: ModelSummary, pipeline: Pipeline, rows: list[dict]) -> Prediction:
    """Predict each row. A missing value is None: the imputer fills it."""
    features = pd.DataFrame(rows, columns=summary.features).astype(float)
    return Prediction(summary.name, summary.technique, summary.target, predict_values(pipeline, summary.task, features))
