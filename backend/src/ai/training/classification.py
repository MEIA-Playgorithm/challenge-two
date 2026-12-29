"""The report's binary candidate grid, selected by validation log loss before refitting."""

import numpy as np
import pandas as pd

from ai.ml_client import MlClient
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion, SplitSeasons, TrainingSpec
from errors import InvalidDataError


def roc(actual: np.ndarray, probability: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Group tied thresholds and require both classes."""
    if set(actual) != {0, 1}:
        raise InvalidDataError("classifier evaluation requires both binary classes")
    order = np.argsort(-probability, kind="stable")
    labels, ranked = actual[order], probability[order]
    ends = np.r_[np.flatnonzero(np.diff(ranked)), len(ranked) - 1]
    positives = np.cumsum(labels)[ends]
    return np.r_[0.0, (1 + ends - positives) / (len(actual) - actual.sum())], np.r_[0.0, positives / actual.sum()]


def metrics(actual: np.ndarray, probability: np.ndarray) -> dict[str, float]:
    """Score binary probabilities at threshold 0.5."""
    p = np.clip(np.asarray(probability, dtype=float), 1e-15, 1 - 1e-15)
    x, y = roc(actual, p)
    return {
        "accuracy": float(np.mean((p >= 0.5) == actual)),
        "log_loss": float(-np.mean(actual * np.log(p) + (1 - actual) * np.log1p(-p))),
        "brier_score": float(np.mean((actual - p) ** 2)),
        "roc_auc": float(np.trapezoid(y, x)),
    }


def outcome(actual: np.ndarray, p: np.ndarray) -> dict:
    """Calibration, confusion and ROC, computed without changing fitted settings."""
    bins = []
    for i in range(10):
        mask = (p >= i / 10) & ((p < (i + 1) / 10) if i < 9 else (p <= 1))
        if mask.any():
            bins.append(
                {"predicted": float(p[mask].mean()), "observed": float(actual[mask].mean()), "n": int(mask.sum())}
            )
    x, y = roc(actual, p)
    return {
        "calibration": {
            "bins": bins,
            "ece": sum(abs(b["predicted"] - b["observed"]) * b["n"] for b in bins) / len(actual),
        },
        "confusion": [[int(np.sum((actual == truth) & ((p >= 0.5) == guess))) for guess in [0, 1]] for truth in [0, 1]],
        "roc": np.column_stack([x, y]).tolist(),
    }


def train_classifiers(
    ml: MlClient,
    repository: ModelRepository,
    spec: TrainingSpec,
    features: list[str],
    rows: pd.DataFrame,
    seasons: SplitSeasons,
) -> ModelVersion:
    """Fit six candidates, choose on validation, measure importance there, then refit and score test."""
    train = rows[rows.season_start < seasons.validation_season]
    validation = rows[rows.season_start == seasons.validation_season]
    test = rows[rows.season_start == seasons.test_season]
    if train.empty or validation.empty or test.empty:
        raise InvalidDataError("classifiers require all three temporal splits")
    final = pd.concat([train, validation])
    candidates = [(f"logistic_C{c:g}", "logistic_regression", {"C": c}) for c in (0.1, 1.0, 10.0)]
    candidates += [("random_forest", "random_forest", {})]
    candidates += [
        (f"gradient_boosting_l2_{l2:g}", "gradient_boosting", {"l2_regularization": l2}) for l2 in (1.0, 10.0)
    ]
    comparisons, trials = [], {}
    actual = validation.home_win.to_numpy()
    for name, algorithm, parameters in candidates:
        model = ml.train(
            algorithm,
            features,
            spec.targets,
            train[features].to_numpy().tolist(),
            train[spec.targets].to_numpy().tolist(),
            parameters=parameters,
            task="classification",
        )
        p = np.asarray(ml.predict(model, validation[features].to_numpy().tolist()))[:, 0]
        comparisons.append(
            {"name": name, "algorithm": algorithm, "parameters": parameters, "validation": metrics(actual, p)}
        )
        trials[name] = model
    selected = min(comparisons, key=lambda entry: entry["validation"]["log_loss"])
    random, importance = np.random.default_rng(42), []
    for feature in features:
        gaps = []
        for _ in range(5):
            permuted = validation.copy()
            permuted[feature] = random.permutation(validation[feature].to_numpy())
            p = np.asarray(ml.predict(trials[selected["name"]], permuted[features].to_numpy().tolist()))[:, 0]
            gaps.append(metrics(actual, p)["log_loss"] - selected["validation"]["log_loss"])
        importance.append(
            {
                "feature": feature,
                "mean_log_loss_increase": float(np.mean(gaps)),
                "std": float(np.std(gaps)),
                "repeats": 5,
            }
        )
    saved, selected_probability = None, None
    for entry in comparisons:
        model = ml.train(
            entry["algorithm"],
            features,
            spec.targets,
            final[features].to_numpy().tolist(),
            final[spec.targets].to_numpy().tolist(),
            parameters=entry["parameters"],
            task="classification",
        )
        p = np.asarray(ml.predict(model, test[features].to_numpy().tolist()))[:, 0]
        entry["test"] = metrics(test.home_win.to_numpy(), p)
        if entry["name"] == selected["name"]:
            saved, selected_probability = model, p
    if saved is None or selected_probability is None:
        raise InvalidDataError("classifier winner was not refitted")
    baselines = {}
    for name, scored, history in [("validation", validation, train), ("test", test, final)]:
        baselines[name] = {
            "home_frequency": metrics(scored.home_win.to_numpy(), np.full(len(scored), history.home_win.mean())),
            "elo": metrics(scored.home_win.to_numpy(), scored.elo_probability.to_numpy()),
        }
    evidence = {
        "selected": selected["name"],
        "selection_metric": "validation_log_loss",
        "candidates": comparisons,
        "baselines": baselines,
        "validation_importance": importance,
        "outcome": outcome(test.home_win.to_numpy(), selected_probability),
        "threshold": 0.5,
        "seed": 42,
    }
    return repository.save(
        ModelVersion(
            name=spec.name,
            data=spec.data,
            algorithm=selected["algorithm"],
            features=features,
            targets=spec.targets,
            first_season=spec.first_season,
            validation_season=seasons.validation_season,
            test_season=seasons.test_season,
            rows={"train": len(train), "validation": len(validation), "final": len(final), "test": len(test)},
            validation=selected["validation"],
            test=metrics(test.home_win.to_numpy(), selected_probability),
            residual_std={},
            model=saved,
            evidence=[{"target": "home_win", "classification": evidence}],
        )
    )
