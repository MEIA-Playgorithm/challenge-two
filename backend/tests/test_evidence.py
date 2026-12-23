import numpy as np
import pandas as pd
import pytest

from ai.training.evidence import build_evidence
from ai.training.leakage import Check
from ai.training.outcome import outcome
from ai.training.training import SplitSeasons, TrainingSpec
from conftest import FakeMlClient

SEASONS = SplitSeasons(validation_season=2021, test_season=2022)
SPEC = TrainingSpec(
    name="tiny",
    data="game_features",
    algorithm="linear_regression",
    targets=["home_margin", "points"],
    first_season=2019,
    baselines={
        "home_margin": {"name": "Season margin", "column": "season_margin"},
        "points": {"name": "Last 10 games", "column": "season_margin"},
    },
    ablation={"margin": ["season_margin"], "rest": ["rest"]},
    features=["guess", "season_margin", "rest"],
)


def tiny_rows() -> pd.DataFrame:
    """Return 8 games in each season. The column guess is the exact target, the column season_margin is near it."""
    target = np.tile([-9.0, -6.0, -3.0, -1.0, 2.0, 4.0, 7.0, 10.0], 4)
    return pd.DataFrame(
        {
            "season_start": np.repeat([2019, 2020, 2021, 2022], 8),
            "game_date": pd.date_range("2020-01-01", periods=32),
            "guess": target,
            "season_margin": target + np.tile([3.0, -3.0, 2.0, -2.0], 8),
            "rest": np.tile([1.0, 2.0], 16),
            "home_margin": target,
            "points": target,
        }
    )


def test_the_evidence_of_each_target() -> None:
    ml = FakeMlClient()
    # The fake model is almost right when it has the column guess, and says 0 without it.
    ml.predictors["home_margin"] = lambda rows: [[1.1 * row.get("guess", 0.0)] * 2 for row in rows]
    model = {"features": SPEC.features, "targets": SPEC.targets, "coefficients": [[2.0, 0.1, 0.0]] * 2}
    earlier = Check("Earlier games only", passed=True, detail="")

    margin, points = build_evidence(ml, SPEC, SPEC.features, tiny_rows(), SEASONS, model, model, earlier)

    assert (margin.target, points.target) == ("home_margin", "points")
    assert [baseline.name for baseline in margin.baselines] == ["Train average", "Season margin"]
    # The model has less error than each rule, so the whole interval is below 0.
    assert all(baseline.mae > 0 and baseline.gap_interval[1] < 0 for baseline in margin.baselines)
    assert [score.algorithm for score in margin.algorithms] == ["linear_regression", "ridge"]
    assert [score.group for score in margin.ablation] == ["All features", "Without margin", "Without rest"]
    assert margin.ablation[0].score == pytest.approx(0.525)
    assert margin.ablation[2].score == margin.ablation[0].score
    assert [item.feature for item in margin.coefficients] == ["guess", "season_margin", "rest"]
    assert [check.test for check in margin.leakage] == ["Season order", "Shuffled target", "Earlier games only"]
    assert margin.leakage[0].passed
    assert len(margin.residuals) == 8
    assert margin.outcome is not None
    assert points.outcome is None


def test_the_season_after_the_test_season_is_scored_when_it_has_rows() -> None:
    ml = FakeMlClient()
    ml.predictors["home_margin"] = lambda rows: [[1.1 * row.get("guess", 0.0)] * 2 for row in rows]
    model = {"features": SPEC.features, "targets": SPEC.targets, "coefficients": [[2.0, 0.1, 0.0]] * 2}
    earlier = Check("Earlier games only", passed=True, detail="")
    rows = tiny_rows()
    next_season = rows[rows["season_start"] == 2022].assign(season_start=2023)

    without, _ = build_evidence(ml, SPEC, SPEC.features, rows, SEASONS, model, model, earlier)
    both = pd.concat([rows, next_season])
    margin, points = build_evidence(ml, SPEC, SPEC.features, both, SEASONS, model, model, earlier)

    assert without.forward is None
    assert margin.forward is not None
    assert (margin.forward.season, margin.forward.rows, margin.forward.winner_right) == (2023, 8, 1.0)
    assert margin.forward.mae == pytest.approx(0.525)
    assert [baseline.name for baseline in margin.forward.baselines] == ["Train average", "Season margin"]
    assert points.forward is not None
    assert points.forward.winner_right is None
    # The numbers of the test season stay the same.
    assert margin.baselines == without.baselines


def test_the_outcome_counts_the_winners() -> None:
    result = outcome(np.array([20.0, 5.0, -5.0, -20.0]), np.array([10.0, -2.0, 3.0, -8.0]), residual_std=10.0)

    # Rows: the home team lost, won. Columns: said lost, said won.
    assert result.confusion == [[1, 1], [1, 1]]
    assert sum(item.n for item in result.calibration.bins) == 4
    assert result.calibration.ece == pytest.approx(np.mean([0.0228, 0.6915, 0.6915, 0.0228]), abs=0.001)
    assert result.roc[0] == (0.0, 0.0)
    assert result.roc[-1] == (1.0, 1.0)
