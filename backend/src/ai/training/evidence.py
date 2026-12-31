"""How good a new model version is: 1 entry for each target. See docs/MODELS.md."""

from typing import get_args

import numpy as np
import pandas as pd

from ai.ml_client import MlClient
from ai.training.error_groups import error_groups
from ai.training.evidence_types import (
    AblationScore,
    AlgorithmScore,
    Baseline,
    Coefficient,
    Evidence,
    Forward,
    LearningPoint,
    Residual,
)
from ai.training.fitting import fit, input_pushes, predict
from ai.training.leakage import Check, season_order, shuffled_target
from ai.training.learning_curve import learning_scores
from ai.training.outcome import outcome
from ai.training.training import Algorithm, SplitSeasons, TrainingSpec

SEED = 42
DRAWS = 1000
RESIDUAL_ROWS = 160
TOP_COEFFICIENTS = 6


def mean_errors(actual: np.ndarray, predicted: np.ndarray) -> np.ndarray:
    """Return the mean absolute error of each target."""
    return np.abs(actual - predicted).mean(axis=0)


def gap_interval(gaps: np.ndarray, days: pd.Series, random: np.random.Generator) -> tuple[float, float]:
    """Return the 95% interval of the mean gap, from random draws of game days with all their rows."""
    by_day = pd.Series(gaps, index=days.to_numpy()).groupby(level=0).agg(["sum", "count"])
    drawn = random.integers(len(by_day), size=(DRAWS, len(by_day)))
    means = by_day["sum"].to_numpy()[drawn].sum(axis=1) / by_day["count"].to_numpy()[drawn].sum(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return float(low), float(high)


def fold_scores(
    ml: MlClient,
    spec: TrainingSpec,
    features: list[str],
    rows: pd.DataFrame,
    validation_season: int,
    validation_predicted: np.ndarray,
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Return the errors of linear regression and ridge on fold A and fold B, by algorithm.

    Fold A scores the season before the validation season, fold B the validation season. Each one trains on the
    earlier seasons. The answer is empty when no season comes before these 2.
    """
    season = rows["season_start"]
    earlier = rows[season < validation_season - 1]
    before_validation = rows[season == validation_season - 1]
    if earlier.empty or before_validation.empty:
        return {}
    train = rows[season < validation_season]
    validation = rows[season == validation_season]
    validation_actual = validation[spec.targets].to_numpy()
    scores = {}
    for algorithm in dict.fromkeys((*get_args(Algorithm), spec.algorithm)):
        model = fit(ml, algorithm, features, spec.targets, earlier)
        fold_a = mean_errors(before_validation[spec.targets].to_numpy(), predict(ml, model, before_validation))
        # The trial model is the fit of fold B with the algorithm of the model.
        if algorithm == spec.algorithm:
            fold_b = mean_errors(validation_actual, validation_predicted)
        else:
            model = fit(ml, algorithm, features, spec.targets, train)
            fold_b = mean_errors(validation_actual, predict(ml, model, validation))
        scores[algorithm] = (fold_a, fold_b)
    return scores


def ablation_scores(
    ml: MlClient,
    spec: TrainingSpec,
    features: list[str],
    train: pd.DataFrame,
    validation: pd.DataFrame,
    validation_predicted: np.ndarray,
) -> dict[str, np.ndarray]:
    """Return the validation errors with all the features, then without each group of features."""
    actual = validation[spec.targets].to_numpy()
    scores = {"All features": mean_errors(actual, validation_predicted)}
    for group, columns in spec.ablation.items():
        kept = [feature for feature in features if feature not in columns]
        model = fit(ml, spec.algorithm, kept, spec.targets, train)
        scores[f"Without {group}"] = mean_errors(actual, predict(ml, model, validation))
    return scores


def score_baselines(
    rule: dict[str, str],
    target: str,
    train: pd.DataFrame,
    test: pd.DataFrame,
    predicted: np.ndarray,
    random: np.random.Generator,
) -> list[Baseline]:
    """Score the 2 simple rules of a target on the rows of test, against the predictions of the model.

    The rules are the average of the train rows, and the column of the rule moved by its average error on them.
    """
    values = train[rule["column"]].fillna(train[rule["column"]].mean())
    shift = (train[target] - values).mean()
    guesses = {
        "Train average": np.full(len(test), train[target].mean()),
        rule["name"]: (test[rule["column"]].fillna(train[rule["column"]].mean()) + shift).to_numpy(),
    }
    actual = test[target].to_numpy()
    model_errors = np.abs(actual - predicted)
    baselines = []
    for name, guess in guesses.items():
        errors = np.abs(actual - guess)
        interval = gap_interval(model_errors - errors, test["game_date"], random)
        baselines.append(Baseline(name, float(errors.mean()), interval))
    return baselines


def score_forward(
    rule: dict[str, str],
    target: str,
    season: int,
    train: pd.DataFrame,
    rows: pd.DataFrame,
    predicted: np.ndarray,
) -> Forward:
    """Score the saved model and the 2 simple rules of a target on the rows of the season after the test season."""
    actual = rows[target].to_numpy()
    # Its own random draws: the numbers of the test season do not change when this season gets rows.
    baselines = score_baselines(rule, target, train, rows, predicted, np.random.default_rng(SEED))
    winner_right = float(((predicted > 0) == (actual > 0)).mean()) if target == "home_margin" else None
    return Forward(season, len(rows), float(np.abs(actual - predicted).mean()), winner_right, baselines)


def build_evidence(
    ml: MlClient,
    spec: TrainingSpec,
    features: list[str],
    rows: pd.DataFrame,
    seasons: SplitSeasons,
    trial_model: dict,
    final_model: dict,
    earlier_games: Check,
) -> list[Evidence]:
    """Return the evidence of each target.

    rows holds the features, the targets, the baseline columns, season_start and game_date from the first season to the
    season after the test season. trial_model learned from the train rows, final_model from the train and validation rows.
    """
    random = np.random.default_rng(SEED)
    season = rows["season_start"]
    train = rows[season < seasons.validation_season]
    validation = rows[season == seasons.validation_season]
    test = rows[season == seasons.test_season]
    final = rows[season <= seasons.validation_season]
    validation_actual = validation[spec.targets].to_numpy()
    validation_predicted = predict(ml, trial_model, validation)
    test_actual = test[spec.targets].to_numpy()
    test_predicted = predict(ml, final_model, test)
    forward_season = seasons.test_season + 1
    forward = rows[season == forward_season]
    forward_predicted = predict(ml, final_model, forward) if not forward.empty else None
    residual_std = (validation_actual - validation_predicted).std(axis=0, ddof=1)

    folds = fold_scores(ml, spec, features, rows, seasons.validation_season, validation_predicted)
    ablation = ablation_scores(ml, spec, features, train, validation, validation_predicted)
    learning = learning_scores(ml, spec, features, train, validation)
    order = season_order(train, final, seasons)
    shuffled = shuffled_target(ml, spec, features, train, validation, random)
    all_pushes = input_pushes(ml, final_model, final)
    chosen = random.choice(len(test), size=min(RESIDUAL_ROWS, len(test)), replace=False)

    evidence = []
    for column, target in enumerate(spec.targets):
        actual, predicted = test_actual[:, column], test_predicted[:, column]
        baselines = score_baselines(spec.baselines[target], target, train, test, predicted, random)
        next_season = None
        if forward_predicted is not None:
            next_season = score_forward(
                spec.baselines[target], target, forward_season, train, forward, forward_predicted[:, column]
            )

        pushes = all_pushes[column]
        largest = np.argsort(-np.abs(pushes))[:TOP_COEFFICIENTS]

        evidence.append(
            Evidence(
                target=target,
                baselines=baselines,
                algorithms=[
                    AlgorithmScore(algorithm, float(a[column]), float(b[column]), float((a[column] + b[column]) / 2))
                    for algorithm, (a, b) in folds.items()
                ],
                ablation=[AblationScore(group, float(errors[column])) for group, errors in ablation.items()],
                learning_curve=[LearningPoint(size, float(a[column]), float(b[column])) for size, a, b in learning],
                coefficients=[Coefficient(features[index], float(pushes[index])) for index in largest],
                leakage=[order, shuffled[column], earlier_games],
                residuals=[Residual(float(predicted[i]), float(actual[i] - predicted[i])) for i in chosen],
                forward=next_season,
                outcome=outcome(predicted, actual, residual_std[column]) if target == "home_margin" else None,
                error_groups=error_groups(
                    validation_actual[:, column], np.maximum(validation_predicted[:, column], 0.0)
                )
                if spec.data == "player_features"
                else [],
            )
        )
    return evidence
