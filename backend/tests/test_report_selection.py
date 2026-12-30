import numpy as np
import pandas as pd

from ai.ml_client import MlClient
from ai.training.lineups import train_lineups
from ai.training.model_repository import ModelRepository
from ai.training.player_comparison import train_players
from ai.training.training import ModelVersion, SplitSeasons, TrainingSpec


class Models(ModelRepository):
    def __init__(self) -> None:
        pass

    def save(self, model: ModelVersion) -> ModelVersion:
        return model


class ProductionMl(MlClient):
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
        assert task == "regression"
        self.fits.append(inputs)
        return {"algorithm": algorithm, "features": features, "targets": targets, "parameters": parameters or {}}

    def predict(self, model: dict, inputs: list[list[float]]) -> list[list[float]]:
        if "coefficients" in model:
            return (np.asarray(inputs) @ np.asarray(model["coefficients"]).T).tolist()
        selected = model["parameters"].get("alpha") == 100
        return [[row[0] + (0 if (selected == (row[1] == 2024)) else 2)] * 3 for row in inputs]


def test_production_freezes_validation_winner_before_test_and_never_fits_test_rows() -> None:
    targets = ["points", "rebounds_total", "assists"]
    features = ["signal", "season_marker", *[f"{target}_last10" for target in targets]]
    rows = pd.DataFrame(
        [
            {
                **dict(zip(features, [value, season, value + 10, value + 10, value + 10], strict=True)),
                **dict.fromkeys(targets, value),
                "season_start": season,
            }
            for season in [2023, 2024, 2025]
            for value in [1.0, 3.0]
        ]
    )
    ml = ProductionMl()
    model = train_players(
        ml,
        Models(),
        TrainingSpec("player_production", "player_features", "ridge", targets, 2019, {}, {}, features),
        features,
        rows,
        SplitSeasons(2024, 2025),
    )
    assert model.evidence[0]["production"]["selected"] == "ridge_100"
    assert model.test["mean_mae"] == 2
    assert len(ml.fits) == 6
    assert [len(fit) for fit in ml.fits] == [2] * 3 + [4] * 3
    assert all(row[1] < 2025 for fit in ml.fits for row in fit)


class SparseMl(MlClient):
    def __init__(self) -> None:
        self.fits: list[list[dict[str, float]]] = []

    def train_sparse(self, inputs: list[dict[str, float]], outputs: list[float], alpha: float) -> dict:
        self.fits.append(inputs)
        return {
            "features": sorted({key for row in inputs for key in row}),
            "alpha": alpha,
            "coefficients": [[0.0] * len({key for row in inputs for key in row})],
        }

    def predict_sparse(self, model: dict, inputs: list[dict[str, float]]) -> list[list[float]]:
        return [[10.0 if model["alpha"] == 100 else 0.0] for _ in inputs]


def test_lineup_grid_selects_and_refits_with_explicit_coverage_and_training_cutoff() -> None:
    rows = pd.DataFrame(
        [
            {
                "season_start": season,
                "game_date": pd.Timestamp(year=season, month=11, day=1),
                "home": (f"h{season}",),
                "away": (f"a{season}",),
                "home_margin": 10.0,
            }
            for season in [2023, 2024, 2025]
        ]
    )
    ml = SparseMl()
    model = train_lineups(ml, Models(), rows, [{"season_start": 2021}], SplitSeasons(2024, 2025))
    evidence = model.evidence[0]["lineups"]
    assert evidence["selected"] == "players_100"
    assert evidence["planner_selected"] == "players_100"
    assert "planner_coefficients" in evidence
    assert evidence["unknown_test_player_slots"] == 2
    assert len(evidence["candidates"]) == 7
    assert evidence["training_last_season"] == 2024
    assert evidence["training_last_day"].startswith("2024-11-01")
    assert evidence["coverage"][0] == {"season_start": 2021, "accepted": 0, "excluded": 1}
    assert len(ml.fits) == 12
    assert all("2025" not in feature for fit in ml.fits for row in fit for feature in row)
