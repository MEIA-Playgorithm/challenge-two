import numpy as np
import pandas as pd
import pytest

from ai.ml_client import MlClient
from ai.training.classification import metrics, train_classifiers
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion, SplitSeasons, TrainingSpec


class Models(ModelRepository):
    def __init__(self) -> None:
        pass

    def save(self, model: ModelVersion) -> ModelVersion:
        return model


class ClassifierMl(MlClient):
    def __init__(self) -> None:
        self.fits: list[list[list[float]]] = []

    def train(
        self,
        algorithm: str,
        features: list[str],
        targets: list[str],
        inputs: list[list[float]],
        outputs: list[list[float]],
        parameters: dict[str, float] | None = None,
        task: str | None = None,
    ) -> dict:
        assert task == "classification"
        self.fits.append(inputs)
        return {"algorithm": algorithm, "features": features, "parameters": parameters or {}}

    def predict(self, model: dict, inputs: list[list[float]]) -> list[list[float]]:
        result = []
        for signal, season in inputs:
            selected = model["parameters"].get("C") == 1
            confidence = (0.9 if selected else 0.6) if season == 2024 else (0.55 if selected else 0.99)
            result.append([confidence if signal > 0 else 1 - confidence])
        return result


def test_classifier_winner_is_fixed_before_reading_test_scores() -> None:
    rows = pd.DataFrame(
        [
            {
                "season_start": season,
                "marker": season,
                "signal": signal,
                "home_win": int(signal > 0),
                "elo_probability": 0.6 if signal > 0 else 0.4,
            }
            for season in [2023, 2024, 2025]
            for signal in [-1, 1, -2, 2]
        ]
    )
    spec = TrainingSpec("game_win", "game_features", "win_classifier", ["home_win"], 2019, {}, {}, ["signal", "marker"])
    ml = ClassifierMl()
    model = train_classifiers(ml, Models(), spec, spec.features, rows, SplitSeasons(2024, 2025))
    evidence = model.evidence[0]["classification"]
    assert evidence["selected"] == "logistic_C1"
    assert len(ml.fits) == 12
    assert all(row[1] < 2025 for fit in ml.fits for row in fit)
    assert model.test["log_loss"] > min(c["test"]["log_loss"] for c in evidence["candidates"])
    assert len(evidence["validation_importance"]) == 2
    assert set(evidence["baselines"]["test"]) == {"home_frequency", "elo"}


def test_metrics_handle_ties_at_half_probability() -> None:
    result = metrics(np.array([0, 1, 0, 1]), np.full(4, 0.5))
    assert result == {"accuracy": 0.5, "log_loss": pytest.approx(np.log(2)), "brier_score": 0.25, "roc_auc": 0.5}
