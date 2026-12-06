"""The default plans and the lineup margin of the evaluation step.

The default plan is the port of defaultMinutes in frontend/src/hooks/season/lineup.ts. Keep the 2 in step.
All functions return minutes in the order of the players. A player in out plays 0.
"""

from math import floor

from ai.decision.planning import EvaluationPlayer, MinutesSettings

GAME_MINUTES = 48
STARTERS = 5
# The margin of a game follows the win chance: 0.5 is an even game, and each 0.1 is 2 points.
WIN_CHANCE_POINTS = 20


def plan_margin(players: list[EvaluationPlayer], minutes: list[int], win_chance: float) -> float:
    """Return the margin that the lineup model predicts. Each player counts for his share of the 48 minutes."""
    coefficients = ((player.plus_minus_per_48 or 0.0) / STARTERS for player in players)
    return (win_chance - 0.5) * WIN_CHANCE_POINTS + sum(
        coefficient * played / GAME_MINUTES for coefficient, played in zip(coefficients, minutes, strict=True)
    )


def default_five(players: list[EvaluationPlayer], out: set[str]) -> list[int]:
    """Return the index of the 5 players with the most predicted points. A player in out cannot start.

    The default and equal plans honour only the "out" locks. They ignore starter locks, tired players and doubtful
    players. A broken limit shows in limits_met. The plans are not repaired.
    """
    candidates = [i for i, player in enumerate(players) if player.player_id not in out]
    return sorted(candidates, key=lambda i: players[i].points, reverse=True)[:STARTERS]


def _rotation(players: list[EvaluationPlayer], out: set[str], starters: list[int], size: int) -> list[int]:
    """Return the 5 starters and the players with the most production, up to size players."""
    others = [i for i, player in enumerate(players) if i not in starters and player.player_id not in out]
    others.sort(key=lambda i: players[i].production, reverse=True)
    return [*starters, *others[: max(0, size - len(starters))]]


def default_minutes(
    players: list[EvaluationPlayer], settings: MinutesSettings, out: set[str] | None = None
) -> list[int]:
    """Return the default plan. Minutes follow the production, in steps, from the floor to the cap.

    Starters play at least min_starter. Steps then move until the total is right. The plan may break a limit.
    """
    out = out or set()
    starters = default_five(players, out)
    rotation = _rotation(players, out, starters, settings.max_rotation)
    step = settings.step

    def floor_of(i: int) -> int:
        return settings.min_starter if i in starters else settings.min_player

    total_production = sum(players[i].production for i in rotation)
    minutes = [0] * len(players)
    for i in rotation:
        share = players[i].production / total_production if total_production > 0 else 1 / len(rotation)
        rounded = floor(settings.total * share / step + 0.5) * step
        minutes[i] = min(max(rounded, floor_of(i)), settings.max_player)
    by_production = sorted(rotation, key=lambda i: players[i].production, reverse=True)
    while sum(minutes) < settings.total:
        best = next((i for i in by_production if minutes[i] + step <= settings.max_player), None)
        if best is None:
            break
        minutes[best] += step
    while sum(minutes) > settings.total:
        worst = next((i for i in reversed(by_production) if minutes[i] - step >= floor_of(i)), None)
        if worst is None:
            break
        minutes[worst] -= step
    return minutes


def equal_minutes(players: list[EvaluationPlayer], settings: MinutesSettings, out: set[str] | None = None) -> list[int]:
    """Return the best players with equal minutes, rounded down to a step. Leftover steps go to the best production."""
    out = out or set()
    starters = default_five(players, out)
    rotation = _rotation(players, out, starters, settings.max_rotation)
    by_production = sorted(rotation, key=lambda i: players[i].production, reverse=True)
    if not rotation:
        return [0] * len(players)
    each = settings.total // len(rotation) // settings.step * settings.step
    minutes = [0] * len(players)
    for i in rotation:
        minutes[i] = each
    while sum(minutes) < settings.total:
        given = False
        for i in by_production:
            if sum(minutes) < settings.total and minutes[i] + settings.step <= settings.max_player:
                minutes[i] += settings.step
                given = True
        if not given:
            break
    return minutes
