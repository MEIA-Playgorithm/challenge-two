"""The production of a player and the range of a prediction."""

from ai.prediction.prediction import PlayerPrediction, Range
from ai.training.training import ModelVersion


def weighted_production(prediction: PlayerPrediction, weights: dict[str, float]) -> float:
    """Return the predicted points, rebounds and assists of a player, each times its weight."""
    return (
        weights["points"] * prediction.points
        + weights["rebounds_total"] * prediction.rebounds
        + weights["assists"] * prediction.assists
    )


def eighty_percent_range(value: float, validation_mae: float) -> Range:
    """Return the 80% range of a prediction.

    The 80% range of a normal error is 1.28 standard deviations on each side. The standard deviation of a normal
    error is about 1.25 times its mean absolute error. The range is not below 0 because a stat is never negative.
    """
    half_width = 1.28 * 1.25 * validation_mae
    return Range(value=value, low=max(0.0, value - half_width), high=value + half_width)


def player_range(model: ModelVersion, target: str, value: float) -> Range:
    """Return the 80% range of a prediction of the player model.

    It uses the validation errors of the predictions of the same size. A version without these groups uses the mean error.
    """
    groups = next((entry.get("error_groups") for entry in model.evidence if entry["target"] == target), None)
    if not groups:
        return eighty_percent_range(value, model.validation[f"mae_{target}"])
    group = next((group for group in groups if group["up_to"] is not None and value <= group["up_to"]), groups[-1])
    return Range(value=value, low=max(0.0, value + group["low"]), high=value + group["high"])
