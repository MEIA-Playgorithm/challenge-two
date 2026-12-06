"""The rest problem over the next games, as pure functions on plain data.

A plan says, for each player and each game, whether he plays. Each game needs min_rotation to max_rotation players.
A load-managed player plays at most 1 game of each back-to-back pair. A player locked "out" rests in game 0.
A player locked "starter" plays in game 0. The goal is the sum of value * weight * plays.
back_to_back[g] is True when game g is the second night of a back-to-back, so back_to_back[0] is False.
"""

from ai.decision.planning import RestPlayer
from ai.decisions_client import DecisionsClient

Plays = list[list[bool]]


def rest_objective(players: list[RestPlayer], weights: list[float], plays: Plays) -> float:
    return sum(
        player.value * weights[g] for p, player in enumerate(players) for g in range(len(weights)) if plays[p][g]
    )


def back_to_back_rests(players: list[RestPlayer], back_to_back: list[bool], plays: Plays) -> int:
    """Count the rests of load-managed players in the games of a back-to-back pair (game g and game g - 1).

    A rest because of an "out" lock or the rotation limit in another game is not counted.
    """
    in_pair = [back_to_back[g] or (g + 1 < len(back_to_back) and back_to_back[g + 1]) for g in range(len(back_to_back))]
    return sum(
        not plays[p][g]
        for p, player in enumerate(players)
        if player.load_managed
        for g in range(len(in_pair))
        if in_pair[g]
    )


def meets_rules(
    players: list[RestPlayer], back_to_back: list[bool], min_rotation: int, max_rotation: int, plays: Plays
) -> bool:
    """Return True when the plan meets the rotation limits, the back-to-back rule and the locks."""
    for g in range(len(back_to_back)):
        if not min_rotation <= sum(plays[p][g] for p in range(len(players))) <= max_rotation:
            return False
    for p, player in enumerate(players):
        if player.role == "out" and plays[p][0]:
            return False
        if player.role == "starter" and not plays[p][0]:
            return False
        if player.load_managed and any(
            plays[p][g] and plays[p][g - 1] for g in range(1, len(back_to_back)) if back_to_back[g]
        ):
            return False
    return True


def build_rest_problem(
    players: list[RestPlayer], weights: list[float], back_to_back: list[bool], min_rotation: int, max_rotation: int
) -> dict:
    """Return the 0/1 linear program of the rest plan.

    The variable plays_p_g is 1 when player p plays game g. Each game needs min_rotation to max_rotation players. A player
    locked "out" rests in game 0 and a player locked "starter" plays in game 0. A load-managed player plays at most 1
    game of each back-to-back pair. The goal is the sum of value * weight * plays_p_g.
    """
    games = range(len(weights))
    names = {(p, g): f"plays_{p}_{g}" for p in range(len(players)) for g in games}
    constraints = []
    for g in games:
        terms = {names[p, g]: 1 for p in range(len(players))}
        constraints.append({"terms": terms, "lower": min_rotation, "upper": max_rotation})
    for p, player in enumerate(players):
        if player.role == "out":
            constraints.append({"terms": {names[p, 0]: 1}, "lower": 0, "upper": 0})
        if player.role == "starter":
            constraints.append({"terms": {names[p, 0]: 1}, "lower": 1, "upper": 1})
        if player.load_managed:
            for g in range(1, len(weights)):
                if back_to_back[g]:
                    constraints.append({"terms": {names[p, g - 1]: 1, names[p, g]: 1}, "upper": 1})
    return {
        "variables": list(names.values()),
        "maximize": {names[p, g]: players[p].value * weights[g] for p, g in names},
        "constraints": constraints,
    }


def read_rest_plan(players: list[RestPlayer], weights: list[float], values: dict[str, int]) -> Plays:
    """Return who plays each game from the values of the variables plays_p_g."""
    return [[values[f"plays_{p}_{g}"] > 0.5 for g in range(len(weights))] for p in range(len(players))]


def solve_rest_plan(
    decisions: DecisionsClient,
    players: list[RestPlayer],
    weights: list[float],
    back_to_back: list[bool],
    min_rotation: int,
    max_rotation: int,
) -> tuple[Plays | None, float]:
    """Return the optimal plan and the solve time in seconds. The plan is None when no plan meets the rules."""
    answer = decisions.linear_program(**build_rest_problem(players, weights, back_to_back, min_rotation, max_rotation))
    if answer["status"] != "optimal":
        return None, answer["seconds"]
    return read_rest_plan(players, weights, answer["values"]), answer["seconds"]


def baseline_plan(players: list[RestPlayer], back_to_back: list[bool], max_rotation: int) -> Plays:
    """Return the plan of the simple rule. The result may break the rotation limits: check it with meets_rules.

    In each game the players with the highest value play, up to max_rotation. A load-managed player rests on the
    second night of a back-to-back. In game 0 a player locked "out" rests and a player locked "starter" plays.
    """
    plays = [[False] * len(back_to_back) for _ in players]
    by_value = sorted(range(len(players)), key=lambda p: players[p].value, reverse=True)
    for g in range(len(back_to_back)):
        available = [p for p in by_value if not (back_to_back[g] and players[p].load_managed)]
        if g == 0:
            available = [p for p in by_value if players[p].role != "out"]
            available.sort(key=lambda p: players[p].role != "starter")
        for p in available[:max_rotation]:
            plays[p][g] = True
    return plays
