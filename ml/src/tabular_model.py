"""Stateless numeric classifiers and forest regression, serialized as plain JSON."""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from pydantic import FiniteFloat
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from errors import BadRequestError
from linear_model import check_rows

Algorithm = Literal["logistic_regression", "random_forest", "gradient_boosting"]
Task = Literal["classification", "regression"]


@dataclass(frozen=True)
class Node:
    """A numeric split or a leaf with children equal to -1."""

    feature: int
    threshold: FiniteFloat
    left: int
    right: int
    values: list[FiniteFloat]


@dataclass(frozen=True)
class TabularModel:
    """Numeric model state. Loading a model never executes supplied Python objects."""

    algorithm: Algorithm
    task: Task
    features: list[str]
    targets: list[str]
    parameters: dict[str, FiniteFloat]
    fills: list[FiniteFloat]
    indicators: list[int]
    coefficients: list[FiniteFloat]
    intercept: FiniteFloat
    trees: list[list[Node]]


def check_training(
    algorithm: Algorithm,
    task: Task,
    features: list[str],
    targets: list[str],
    inputs: list[list[float | None]],
    outputs: list[list[float]],
    parameters: dict[str, float],
) -> None:
    """Check dimensions, binary targets and the fixed comparison settings."""
    if not features or not targets:
        raise BadRequestError("features and targets need at least one name")
    check_rows(inputs, len(features), "inputs")
    check_rows(outputs, len(targets), "outputs")
    if len(inputs) != len(outputs):
        raise BadRequestError("inputs and outputs need the same number of rows")
    if task == "classification" and (len(targets) != 1 or set(np.array(outputs).ravel()) != {0, 1}):
        raise BadRequestError("binary classification needs one target with both 0 and 1")
    if task == "regression" and algorithm != "random_forest":
        raise BadRequestError("only random_forest supports regression here")
    allowed = {"logistic_regression": {"C"}, "gradient_boosting": {"l2_regularization"}, "random_forest": set()}
    if set(parameters) - allowed[algorithm]:
        raise BadRequestError("unknown algorithm parameter")
    if parameters.get("C", 0.1) not in (0.1, 1, 10) or parameters.get("l2_regularization", 1) not in (1, 10):
        raise BadRequestError("parameters must use the documented candidate grid")


def train(
    algorithm: Algorithm,
    task: Task,
    features: list[str],
    targets: list[str],
    inputs: list[list[float | None]],
    outputs: list[list[float]],
    parameters: dict[str, float],
) -> TabularModel:
    """Fit preprocessing on training rows and return portable learned numbers."""
    check_training(algorithm, task, features, targets, inputs, outputs, parameters)
    imputer = SimpleImputer(
        strategy="median" if task == "classification" else "mean",
        add_indicator=task == "classification",
        keep_empty_features=True,
    )
    x, y = imputer.fit_transform(np.array(inputs, dtype=float)), np.array(outputs)
    coefficients, intercept, trees = [], 0.0, []
    settings = dict(parameters)
    if algorithm == "logistic_regression":
        settings["C"] = parameters.get("C", 0.1)
        scaler = StandardScaler()
        estimator = LogisticRegression(C=settings["C"], max_iter=2000, random_state=42).fit(
            scaler.fit_transform(x), y.ravel()
        )
        beta = estimator.coef_[0] / scaler.scale_
        coefficients, intercept = beta.tolist(), float(estimator.intercept_[0] - beta @ scaler.mean_)
    elif algorithm == "random_forest":
        if task == "classification":
            estimator = RandomForestClassifier(
                n_estimators=300, max_depth=10, min_samples_leaf=15, max_features="sqrt", random_state=42, n_jobs=2
            ).fit(x, y.ravel())
        else:
            estimator = RandomForestRegressor(
                n_estimators=80, max_depth=12, min_samples_leaf=30, max_features=0.8, random_state=42, n_jobs=2
            ).fit(x, y.ravel() if len(targets) == 1 else y)
        for tree in estimator.estimators_:
            nodes = []
            for i in range(tree.tree_.node_count):
                values = tree.tree_.value[i]
                value = [float(values[0, 1] / values.sum())] if task == "classification" else values[:, 0].tolist()
                nodes.append(
                    Node(
                        int(tree.tree_.feature[i]),
                        float(tree.tree_.threshold[i]),
                        int(tree.tree_.children_left[i]),
                        int(tree.tree_.children_right[i]),
                        value,
                    )
                )
            trees.append(nodes)
    else:
        settings["l2_regularization"] = parameters.get("l2_regularization", 1)
        estimator = HistGradientBoostingClassifier(
            max_iter=200,
            learning_rate=0.05,
            max_depth=3,
            l2_regularization=settings["l2_regularization"],
            early_stopping=False,
            random_state=42,
        ).fit(x, y.ravel())
        state = estimator.__getstate__()
        intercept = float(state["_baseline_prediction"][0, 0])
        for stage in state["_predictors"]:
            nodes = []
            for node in stage[0].nodes:
                leaf = bool(node["is_leaf"])
                nodes.append(
                    Node(
                        int(node["feature_idx"]),
                        0.0 if leaf else float(node["num_threshold"]),
                        -1 if leaf else int(node["left"]),
                        -1 if leaf else int(node["right"]),
                        [float(node["value"])],
                    )
                )
            trees.append(nodes)
    indicators = imputer.indicator_.features_.tolist() if imputer.indicator_ is not None else []
    return TabularModel(
        algorithm,
        task,
        features,
        targets,
        settings,
        imputer.statistics_.tolist(),
        indicators,
        coefficients,
        intercept,
        trees,
    )


def tree_values(nodes: list[Node], x: np.ndarray, width: int) -> np.ndarray:
    """Validate forward-only child links and traverse each row."""
    if not nodes:
        raise BadRequestError("a tree needs nodes")
    for i, node in enumerate(nodes):
        if len(node.values) != width:
            raise BadRequestError("tree output width differs from targets")
        if node.left == node.right == -1:
            continue
        if not (0 <= node.feature < x.shape[1] and i < node.left < len(nodes) and i < node.right < len(nodes)):
            raise BadRequestError("invalid tree split or child index")
    output = []
    for row in x:
        current = 0
        while nodes[current].left != -1:
            node = nodes[current]
            current = node.left if row[node.feature] <= node.threshold else node.right
        output.append(nodes[current].values)
    return np.asarray(output)


def predict(model: TabularModel, inputs: list[list[float | None]]) -> list[list[float]]:
    """Return positive-class probabilities or regression values, in target order."""
    check_rows(inputs, len(model.features), "inputs")
    if len(model.fills) != len(model.features) or any(i < 0 or i >= len(model.features) for i in model.indicators):
        raise BadRequestError("invalid preprocessing dimensions")
    if model.task == "classification" and len(model.targets) != 1:
        raise BadRequestError("binary classification needs one target")
    rows = np.array(inputs, dtype=float)
    missing = np.isnan(rows)
    x = np.concatenate([np.where(missing, model.fills, rows), missing[:, model.indicators]], axis=1)
    if model.algorithm == "logistic_regression":
        if len(model.coefficients) != x.shape[1]:
            raise BadRequestError("invalid coefficient width")
        raw = x @ np.array(model.coefficients) + model.intercept
        return (1 / (1 + np.exp(-np.clip(raw, -700, 700))))[:, None].tolist()
    if not model.trees:
        raise BadRequestError("an ensemble needs trees")
    if model.algorithm == "random_forest":
        x = x.astype(np.float32)
    values = np.stack([tree_values(nodes, x, len(model.targets)) for nodes in model.trees])
    if model.algorithm == "random_forest":
        return values.mean(axis=0).tolist()
    raw = model.intercept + values.sum(axis=0)
    return (1 / (1 + np.exp(-np.clip(raw, -700, 700)))).tolist()
