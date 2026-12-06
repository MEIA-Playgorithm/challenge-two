from ai.decision.minutes_problem import allowed_minutes
from ai.decision.planning import MinutesPlayer, MinutesSettings
from ai.decisions_client import DecisionsClient


def build_minutes_problem(players: list[MinutesPlayer], settings: MinutesSettings) -> dict | None:
    """Return the 0/1 linear program of the minutes plan, or None when it has no solution at once.

    The variable minutes_p_k is 1 when player p plays k minutes. Each player takes at most 1 value. No value means
    0 minutes. A starter takes exactly 1 value, and his values start at min_starter. The values of a tired player
    stop at max_tired, so the caps need no extra constraint. The minutes add up to the total, and the number of
    players with a value is between min_rotation and max_rotation. The goal is the sum of value * k * minutes_p_k.
    """
    values = [[k for k in allowed_minutes(player, settings) if k > 0] for player in players]
    # A starter with no value cannot play: the plan has no solution.
    if any(player.role == "starter" and not ks for player, ks in zip(players, values, strict=True)):
        return None
    names = [(f"minutes_{p}_{k}", p, k) for p, ks in enumerate(values) for k in ks]
    if not names:
        return None
    constraints = []
    for p, player in enumerate(players):
        terms = {name: 1 for name, owner, _ in names if owner == p}
        if not terms:
            continue
        constraint = {"terms": terms, "upper": 1}
        if player.role == "starter":
            constraint["lower"] = 1
        constraints.append(constraint)
    constraints.append({"terms": {name: k for name, _, k in names}, "lower": settings.total, "upper": settings.total})
    constraints.append(
        {
            "terms": dict.fromkeys((name for name, _, _ in names), 1),
            "lower": settings.min_rotation,
            "upper": settings.max_rotation,
        }
    )
    return {
        "variables": [name for name, _, _ in names],
        "maximize": {name: players[p].value * k for name, p, k in names},
        "constraints": constraints,
    }


def read_minutes(players: list[MinutesPlayer], values: dict[str, int]) -> list[int]:
    """Return the minutes of each player from the values of the variables minutes_p_k."""
    minutes = [0] * len(players)
    for name, value in values.items():
        if value > 0.5:
            _, p, k = name.split("_")
            minutes[int(p)] = int(k)
    return minutes


def solve_linear_programming(
    decisions: DecisionsClient, players: list[MinutesPlayer], settings: MinutesSettings
) -> tuple[list[int], float] | None:
    """Return the optimal minutes and the solve time in seconds, or None when no plan meets the limits."""
    problem = build_minutes_problem(players, settings)
    if problem is None:
        return None
    answer = decisions.linear_program(**problem)
    if answer["status"] != "optimal":
        return None
    return read_minutes(players, answer["values"]), answer["seconds"]
