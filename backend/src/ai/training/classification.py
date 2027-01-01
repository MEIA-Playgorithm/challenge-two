"""The binary candidate grid of the winner of a game and of the players who play, selected by the mean log loss of rolling seasons before refitting.

Each season of the selection is scored by a model that saw only earlier seasons. The test season takes no part.
"""

from collections.abc import Callable

import numpy as np
import pandas as pd

from ai.ml_client import MlClient
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion, SplitSeasons, TrainingSpec
from errors import InvalidDataError

# The seasons that choose the candidate: the validation season and the 3 seasons before it.
SELECTION_SEASONS = 4
Candidates = tuple[tuple[str, str, dict[str, float]], ...]
CANDIDATES: Candidates = (
    ("logistic_C0.1", "logistic_regression", {"C": 0.1}),
    ("logistic_C1", "logistic_regression", {"C": 1.0}),
    ("logistic_C10", "logistic_regression", {"C": 10.0}),
    ("elastic_net_C0.03", "elastic_net", {"C": 0.03}),
    ("elastic_net_C0.1", "elastic_net", {"C": 0.1}),
    ("decision_tree_depth_3", "decision_tree", {"max_depth": 3.0}),
    ("decision_tree_depth_4", "decision_tree", {"max_depth": 4.0}),
    ("random_forest", "random_forest", {}),
    ("gradient_boosting_l2_1", "gradient_boosting", {"l2_regularization": 1.0}),
    ("gradient_boosting_l2_10", "gradient_boosting", {"l2_regularization": 10.0}),
)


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
    """Score binary probabilities at threshold 0.5. The positive class is a home win, or a player who plays.

    Precision is 0 when nothing is said positive, and F1 is 0 when nothing is said positive and right.
    """
    p = np.clip(np.asarray(probability, dtype=float), 1e-15, 1 - 1e-15)
    x, y = roc(actual, p)
    said = p >= 0.5
    hits = float(np.sum(said & (actual == 1)))
    return {
        "accuracy": float(np.mean(said == actual)),
        "precision": hits / max(float(said.sum()), 1.0),
        "recall": hits / float(np.sum(actual == 1)),
        "f1": 2 * hits / float(said.sum() + np.sum(actual == 1)),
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


def mean_metrics(folds: list[dict[str, float]]) -> dict[str, float]:
    return {name: float(np.mean([fold[name] for fold in folds])) for name in folds[0]}


# Scores the simple rules on some rows, from the earlier rows.
Rules = Callable[[pd.DataFrame, pd.DataFrame], dict[str, dict[str, float]]]


def win_rule_metrics(scored: pd.DataFrame, history: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Score the 2 simple rules: the share of home wins so far, and the Elo rating alone."""
    actual = scored.home_win.to_numpy()
    return {
        "home_frequency": metrics(actual, np.full(len(scored), history.home_win.mean())),
        "elo": metrics(actual, scored.elo_probability.to_numpy()),
    }


def train_classifiers(
    ml: MlClient,
    repository: ModelRepository,
    spec: TrainingSpec,
    features: list[str],
    rows: pd.DataFrame,
    seasons: SplitSeasons,
    rules: Rules = win_rule_metrics,
    candidates: Candidates = CANDIDATES,
) -> ModelVersion:
    """Choose the candidate on rolling seasons, measure the importance on the last one, then refit and score the test."""
    target = spec.targets[0]
    train = rows[rows.season_start < seasons.validation_season]
    validation = rows[rows.season_start == seasons.validation_season]
    test = rows[rows.season_start == seasons.test_season]
    if train.empty or validation.empty or test.empty:
        raise InvalidDataError("classifiers require all three temporal splits")
    final = pd.concat([train, validation])

    def fitted(algorithm: str, parameters: dict[str, float], history: pd.DataFrame) -> dict:
        return ml.train(
            algorithm,
            features,
            spec.targets,
            history[features].to_numpy().tolist(),
            history[spec.targets].to_numpy().tolist(),
            parameters=parameters,
            task="classification",
        )

    # Each fold trains on every season before the scored one. The last fold is the validation season.
    known = sorted(final.season_start.unique())
    scored_seasons = known[1:][-SELECTION_SEASONS:]
    comparisons, trials = [], {}
    for name, algorithm, parameters in candidates:
        folds = []
        for season in scored_seasons:
            scored = final[final.season_start == season]
            trials[name] = fitted(algorithm, parameters, final[final.season_start < season])
            p = np.asarray(ml.predict(trials[name], scored[features].to_numpy().tolist()))[:, 0]
            folds.append({"season": int(season), **metrics(scored[target].to_numpy(), p)})
        losses = [fold["log_loss"] for fold in folds]
        comparisons.append(
            {
                "name": name,
                "algorithm": algorithm,
                "parameters": parameters,
                "folds": folds,
                "validation": mean_metrics([{k: v for k, v in fold.items() if k != "season"} for fold in folds]),
                "log_loss_std": float(np.std(losses, ddof=1)) if len(losses) > 1 else 0.0,
            }
        )
    selected = min(comparisons, key=lambda entry: entry["validation"]["log_loss"])
    actual = validation[target].to_numpy()
    last_loss = selected["folds"][-1]["log_loss"]
    random, importance = np.random.default_rng(42), []
    for feature in features:
        gaps = []
        for _ in range(5):
            permuted = validation.copy()
            permuted[feature] = random.permutation(validation[feature].to_numpy())
            p = np.asarray(ml.predict(trials[selected["name"]], permuted[features].to_numpy().tolist()))[:, 0]
            gaps.append(metrics(actual, p)["log_loss"] - last_loss)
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
        model = fitted(entry["algorithm"], entry["parameters"], final)
        p = np.asarray(ml.predict(model, test[features].to_numpy().tolist()))[:, 0]
        entry["test"] = metrics(test[target].to_numpy(), p)
        if entry["name"] == selected["name"]:
            saved, selected_probability = model, p
    if saved is None or selected_probability is None:
        raise InvalidDataError("classifier winner was not refitted")
    rule_folds = [
        rules(final[final.season_start == season], final[final.season_start < season]) for season in scored_seasons
    ]
    baselines = {
        "validation": {name: mean_metrics([fold[name] for fold in rule_folds]) for name in rule_folds[0]},
        "test": rules(test, final),
    }
    evidence = {
        "selected": selected["name"],
        "selection_metric": "mean_log_loss",
        "selection_seasons": [int(season) for season in scored_seasons],
        "candidates": comparisons,
        "baselines": baselines,
        "validation_importance": importance,
        "outcome": outcome(test[target].to_numpy(), selected_probability),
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
            test=metrics(test[target].to_numpy(), selected_probability),
            residual_std={},
            model=saved,
            evidence=[{"target": target, "classification": evidence}],
        )
    )
