"""The efforts of the next games: the 2 rules, the states of the Markov decision process (MDP) and a forward pass.

A state is the game, the wins so far, the minutes left in the budget and the effort of the game before.
See docs/NEXT_GAMES.md.
"""

from collections import defaultdict
from collections.abc import Callable
from itertools import product

from ai.decision.next_games import NextGamesSettings

# The action of a last state. Its reward is 1 when the goal is reached.
END = "end"
# Chooses the effort of a game from the game, the wins, the minutes left and the effort before.
Choice = Callable[[int, int, int, str], str]


def effort_budget(games: int, settings: NextGamesSettings) -> int:
    """Return the most minutes of the efforts of all the games. A single game has no limit."""
    return settings.budget_per_game * games if games > 1 else max(settings.efforts.values())


def allowed_plans(
    possible: list[list[str]], back_to_back: list[bool], settings: NextGamesSettings
) -> list[tuple[str, ...]]:
    """Return every choice of 1 effort for each game that respects the budget and the back-to-back rule.

    possible holds the efforts of each game that have a plan.
    """
    budget = effort_budget(len(possible), settings)
    plans = []
    for plan in product(*possible):
        minutes = [settings.efforts[effort] for effort in plan]
        rested = all(
            minutes[game - 1] + minutes[game] <= settings.back_to_back_budget
            for game in range(1, len(plan))
            if back_to_back[game]
        )
        if rested and sum(minutes) <= budget:
            plans.append(plan)
    return plans


def most_effort(plans: list[tuple[str, ...]], order: list[int], settings: NextGamesSettings) -> tuple[str, ...]:
    """Return the plan with the most effort in the first game of the order, then in the second, and so on."""
    return max(plans, key=lambda plan: [settings.efforts[plan[game]] for game in order])


def state_name(game: int, wins: int, left: int, previous: str) -> str:
    return f"game {game} | wins {wins} | left {left} | after {previous}"


def effort_states(
    plans: list[tuple[str, ...]], chances: list[dict[str, float]], target: int, settings: NextGamesSettings
) -> dict[str, dict]:
    """Return the states of the MDP for the decisions service.

    An action is an effort that some allowed plan has next, from the lightest to the hardest: the first one wins a tie.
    """
    games = len(chances)
    states = {}
    # Each state (wins, minutes left, effort before) with the efforts of one way to reach it.
    frontier = {(0, effort_budget(games, settings), ""): ()}
    for game in range(games):
        following = {}
        for (wins, left, previous), chosen in frontier.items():
            actions = {}
            for effort, minutes in settings.efforts.items():
                if not any(plan[: game + 1] == (*chosen, effort) for plan in plans):
                    continue
                won, lost = (wins + 1, left - minutes, effort), (wins, left - minutes, effort)
                chance = chances[game][effort]
                odds = {state_name(game + 1, *won): chance, state_name(game + 1, *lost): 1 - chance}
                actions[effort] = {"reward": 0.0, "next": odds}
                following[won] = following[lost] = (*chosen, effort)
            states[state_name(game, wins, left, previous)] = actions
        frontier = following
    for wins, left, previous in frontier:
        states[state_name(games, wins, left, previous)] = {END: {"reward": float(wins >= target), "next": {}}}
    return states


def forward_pass(
    choose: Choice, chances: list[dict[str, float]], settings: NextGamesSettings
) -> tuple[dict[tuple[int, int, str], float], dict[int, float]]:
    """Follow the choices over every result of the games.

    Return the chance of each (game, wins before it, effort), and the chance of each number of wins at the end.
    """
    games = len(chances)
    frontier = {(0, effort_budget(games, settings), ""): 1.0}
    decisions = defaultdict(float)
    for game in range(games):
        following = defaultdict(float)
        for (wins, left, previous), reached in frontier.items():
            effort = choose(game, wins, left, previous)
            decisions[(game, wins, effort)] += reached
            after = left - settings.efforts[effort]
            following[(wins + 1, after, effort)] += reached * chances[game][effort]
            following[(wins, after, effort)] += reached * (1 - chances[game][effort])
        frontier = following
    totals = defaultdict(float)
    for (wins, _, _), reached in frontier.items():
        totals[wins] += reached
    return dict(decisions), dict(totals)
