"""The 80% range of a player uses the errors of the predictions of the same size."""

from dataclasses import asdict

import numpy as np

from ai.prediction.production import eighty_percent_range, player_range
from ai.training.error_groups import error_groups
from ai.training.training import ModelVersion


def model(groups: list[dict]) -> ModelVersion:
    return ModelVersion(
        name="player_performance",
        data="player_features",
        algorithm="ridge",
        features=[],
        targets=["points"],
        first_season=2019,
        validation_season=2024,
        test_season=2025,
        rows={},
        validation={"mae_points": 4.0},
        test={},
        residual_std={},
        model={},
        evidence=[{"target": "points", "error_groups": groups}],
    )


def test_each_group_holds_80_percent_of_its_errors_when_the_stars_miss_by_more() -> None:
    random = np.random.default_rng(1)
    predicted = random.uniform(0, 30, 16_000)
    actual = predicted + random.normal(0, 1 + predicted / 4)
    version = model([asdict(group) for group in error_groups(actual, predicted)])

    for low, high in ((0, 5), (12, 17), (25, 30)):
        chosen = (predicted >= low) & (predicted < high)
        ranges = [player_range(version, "points", value) for value in predicted[chosen]]
        # A range stops at 0, and these made-up results do not.
        inside = [found.low <= max(real, 0) <= found.high for found, real in zip(ranges, actual[chosen], strict=True)]
        assert 0.77 <= sum(inside) / len(inside) <= 0.85


def test_the_prediction_stays_inside_its_range_and_the_last_group_has_no_limit() -> None:
    groups = error_groups(np.arange(1000.0) + 5, np.arange(1000.0))

    assert len(groups) == 8
    assert groups[-1].up_to is None
    assert all(group.low <= 0 <= group.high for group in groups)
    found = player_range(model([asdict(group) for group in groups]), "points", 5000.0)
    assert (found.low, found.value, found.high) == (5000.0, 5000.0, 5005.0)


def test_few_rows_give_no_groups_and_the_range_uses_the_mean_error() -> None:
    assert error_groups(np.arange(799.0), np.arange(799.0)) == []
    assert player_range(model([]), "points", 10.0) == eighty_percent_range(10.0, 4.0)
