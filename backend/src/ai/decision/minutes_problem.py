"""The minutes problem: the rules that the linear program and the evaluation share.

A plan gives each player 0 minutes, or between min_player and max_player minutes in steps of step. The plan has
total minutes and min_rotation to max_rotation players on court. A tired player plays at most max_tired minutes.
A player who is out plays 0. A starter plays at least min_starter. The goal is the sum of value * minutes.
"""

from ai.decision.planning import MinutesPlayer, MinutesSettings


def cap_of(player: MinutesPlayer, settings: MinutesSettings) -> int:
    return settings.max_tired if player.tired else settings.max_player


def floor_of(player: MinutesPlayer, settings: MinutesSettings) -> int:
    return settings.min_starter if player.role == "starter" else settings.min_player


def allowed_minutes(player: MinutesPlayer, settings: MinutesSettings) -> list[int]:
    """Return the minutes that the player may play. A starter cannot play 0. A player who is out plays only 0."""
    if player.role == "out":
        return [0]
    values = list(range(floor_of(player, settings), cap_of(player, settings) + 1, settings.step))
    return values if player.role == "starter" else [0, *values]


def objective(players: list[MinutesPlayer], minutes: list[int]) -> float:
    return sum(player.value * played for player, played in zip(players, minutes, strict=True))


def meets_limits(players: list[MinutesPlayer], minutes: list[int], settings: MinutesSettings) -> bool:
    """Return True when the minutes meet every limit."""
    rotation = sum(1 for played in minutes if played > 0)
    return (
        sum(minutes) == settings.total
        and settings.min_rotation <= rotation <= settings.max_rotation
        and all(played in allowed_minutes(player, settings) for player, played in zip(players, minutes, strict=True))
    )
