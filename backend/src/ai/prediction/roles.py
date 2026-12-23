"""The role of a player: fixed rules on his predicted stats for 36 minutes. See docs/MODELS.md."""

from ai.prediction.prediction import PlayerPrediction

ROLES = ("Creator", "Interior big", "Scoring wing", "Connector")


def per_36(value: float, minutes: float) -> float:
    return value / minutes * 36


def player_role(prediction: PlayerPrediction | None, minutes: float | None, position: str) -> str | None:
    """Return the first role whose rule fits, or None with no prediction or fewer than 4 predicted minutes."""
    if prediction is None or minutes is None or minutes < 4:
        return None
    if per_36(prediction.assists, minutes) >= 5.5:
        return "Creator"
    if per_36(prediction.rebounds, minutes) >= 9.5 or position == "C":
        return "Interior big"
    if per_36(prediction.points, minutes) >= 19:
        return "Scoring wing"
    return "Connector"
