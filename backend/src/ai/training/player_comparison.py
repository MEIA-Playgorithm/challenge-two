"""Report production comparison, separate from the operational four-output minutes model."""

import numpy as np
import pandas as pd

from ai.ml_client import MlClient
from ai.training.model_repository import ModelRepository
from ai.training.scores import score
from ai.training.training import ModelVersion, SplitSeasons, TrainingSpec
from errors import InvalidDataError


def baseline_model(features: list[str], targets: list[str]) -> dict:
    """Encode the last-ten rule using the existing numeric prediction contract."""
    return {
        "algorithm": "linear_regression",
        "features": features,
        "targets": targets,
        "feature_means": [0.0] * len(features),
        "intercepts": [0.0] * len(targets),
        "coefficients": [[float(feature == f"{target}_last10") for feature in features] for target in targets],
    }


def train_players(
    ml: MlClient,
    repository: ModelRepository,
    spec: TrainingSpec,
    features: list[str],
    rows: pd.DataFrame,
    seasons: SplitSeasons,
) -> ModelVersion:
    """Choose on mean validation MAE across the three production targets, including the baseline."""
    train = rows[rows.season_start < seasons.validation_season]
    validation = rows[rows.season_start == seasons.validation_season]
    test = rows[rows.season_start == seasons.test_season]
    if train.empty or validation.empty or test.empty:
        raise InvalidDataError("production comparison requires all three temporal splits")
    final = pd.concat([train, validation])
    candidates = [
        ("ridge_1", "ridge", {"alpha": 1.0}),
        ("ridge_100", "ridge", {"alpha": 100.0}),
        ("forest", "random_forest", {}),
        ("last10_mean", "linear_regression", {}),
    ]
    comparisons, trials = [], {}
    for name, algorithm, parameters in candidates:
        model = (
            baseline_model(features, spec.targets)
            if name == "last10_mean"
            else ml.train(
                algorithm,
                features,
                spec.targets,
                train[features].to_numpy().tolist(),
                train[spec.targets].to_numpy().tolist(),
                parameters=parameters,
                task="regression",
            )
        )
        predicted = np.asarray(ml.predict(model, validation[features].to_numpy().tolist()))
        comparisons.append(
            {
                "name": name,
                "algorithm": algorithm,
                "parameters": parameters,
                "validation": score(spec.targets, validation[spec.targets].to_numpy(), predicted),
            }
        )
        trials[name] = predicted
    selected = min(comparisons, key=lambda entry: entry["validation"]["mean_mae"])
    selected_model, selected_prediction = None, None
    for entry in comparisons:
        model = (
            baseline_model(features, spec.targets)
            if entry["name"] == "last10_mean"
            else ml.train(
                entry["algorithm"],
                features,
                spec.targets,
                final[features].to_numpy().tolist(),
                final[spec.targets].to_numpy().tolist(),
                parameters=entry["parameters"],
                task="regression",
            )
        )
        predicted = np.asarray(ml.predict(model, test[features].to_numpy().tolist()))
        entry["test"] = score(spec.targets, test[spec.targets].to_numpy(), predicted)
        if entry["name"] == selected["name"]:
            selected_model, selected_prediction = model, predicted
    if selected_model is None or selected_prediction is None:
        raise InvalidDataError("production winner was not refitted")
    residual = (validation[spec.targets].to_numpy() - trials[selected["name"]]).std(axis=0, ddof=1)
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
            test=score(spec.targets, test[spec.targets].to_numpy(), selected_prediction),
            residual_std=dict(zip(spec.targets, residual.tolist(), strict=True)),
            model=selected_model,
            evidence=[
                {
                    "target": "production",
                    "production": {
                        "selected": selected["name"],
                        "selection_metric": "validation_mean_mae",
                        "candidates": comparisons,
                    },
                }
            ],
        )
    )
