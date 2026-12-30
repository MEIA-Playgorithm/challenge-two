"""The fixed rules for the role of a player, on his predicted stats for 36 minutes. See docs/MODELS.md.

They give the roles when no role model is active. The learned roles are in learned_roles.py.
"""

from ai.prediction.prediction import PlayerPrediction

ROLES = ("Creator", "Interior big", "Scoring wing", "Connector")


# A player with fewer predicted minutes has no role.
FEWEST_MINUTES = 4


def enough_minutes(minutes: float | None) -> bool:
    return minutes is not None and minutes >= FEWEST_MINUTES


def per_36(value: float, minutes: float) -> float:
    return value / minutes * 36


def player_role(prediction: PlayerPrediction | None, minutes: float | None, position: str) -> str | None:
    """Return the first role whose rule fits, or None with no prediction or fewer than 4 predicted minutes."""
    if prediction is None or minutes is None or minutes < FEWEST_MINUTES:
        return None
    if per_36(prediction.assists, minutes) >= 5.5:
        return "Creator"
    if per_36(prediction.rebounds, minutes) >= 9.5 or position == "C":
        return "Interior big"
    if per_36(prediction.points, minutes) >= 19:
        return "Scoring wing"
    return "Connector"
