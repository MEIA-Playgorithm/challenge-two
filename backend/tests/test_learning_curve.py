import numpy as np
import pandas as pd
import pytest

from ai.training import learning_curve
from ai.training.learning_curve import SAMPLES, learning_scores
from ai.training.training import TrainingSpec
from conftest import FakeMlClient

SPEC = TrainingSpec(
    name="tiny",
    data="game_features",
    algorithm="linear_regression",
    targets=["home_margin", "points"],
    first_season=2019,
    baselines={},
    ablation={},
    features=["guess"],
)


def rows(count: int) -> pd.DataFrame:
    target = np.arange(1.0, count + 1)
    return pd.DataFrame({"guess": target, "home_margin": target, "points": target})


def test_the_curve_has_a_point_for_each_smaller_size_and_one_for_all_the_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(learning_curve, "SIZES", (2, 5, 10, 50))
    ml = FakeMlClient()
    # The first target is always 1 too high, and the second one is right.
    ml.predictors["home_margin"] = lambda lines: [[line["guess"] + 1, line["guess"]] for line in lines]
    sizes = []
    train = ml.train
    monkeypatch.setattr(ml, "train", lambda *args: sizes.append(len(args[3])) or train(*args))

    points = learning_scores(ml, SPEC, SPEC.features, rows(10), rows(4))

    assert [size for size, _, _ in points] == [2, 5, 10]
    assert sizes == [2] * SAMPLES + [5] * SAMPLES + [10]
    for _, own, unseen in points:
        assert own.tolist() == unseen.tolist() == [1.0, 0.0]
