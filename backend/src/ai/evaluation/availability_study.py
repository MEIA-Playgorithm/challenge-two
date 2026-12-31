"""Test what the model of who plays gives to the plan of the day before, for each threshold of its chance."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date

import numpy as np

from ai.decision.plan_service import PlanService
from ai.decision.planning import PlanRequest
from ai.evaluation.absence_study import ROTATION_MINUTES
from ai.evaluation.decision_backtest import difference
from ai.evaluation.evaluation import Difference
from ai.evaluation.real_value import minutes_value, real_rates, scaled
from ai.prediction.box_score_service import BoxScoreService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import GamePlayer, GamePlayers
from features.usual_rotation import TEAM_MINUTES, is_absent

RULE = "rule"
# The plan of a coach who knows who plays: the most that a better chance could give.
KNOWN = "known"

# Does the player count as available, from his line and his chance to play?
Choice = Callable[[GamePlayer, float], bool]


@dataclass(frozen=True)
class ChoiceTrial:
    """A plan of 1 way to say who plays. gain is the real value of its minutes minus the ones of the coach."""

    day: date
    gain: float
    absent_share: float
    # The rotation players who were left out and played, and the ones who were counted in and did not play.
    wrong_absences: int
    wrong_presences: int


@dataclass(frozen=True)
class ChoiceScore:
    """The mean over the games. change is the gain in production against the rule of the app."""

    name: str
    games: int
    gain: Difference
    change: Difference
    absent_share: float
    absent_share_change: Difference
    wrong_absences: float
    wrong_presences: float


def by_rule(player: GamePlayer, chance: float) -> bool:
    del chance
    return not is_absent(player.status, player.missed_games)


def by_chance(threshold: float) -> Choice:
    return lambda player, chance: player.status != "Out" and chance >= threshold


def choice_trials(
    services: tuple[GamePlayersService, BoxScoreService, PlanService],
    weights: dict[str, float],
    game: tuple[str, str],
    chances: dict[str, float],
    choices: dict[str, Choice],
) -> dict[str, ChoiceTrial] | None:
    """Plan a game with each way to say who plays, as DecisionBacktest does with the players of the day before.

    A planned player who did not play gives nothing. A game where 1 of the ways has no plan does not count. A player
    with no chance of the model follows the rule of the app.
    """
    players, box_scores, plans = services
    listed = players.players(*game)
    box_score = box_scores.box_score(*game)
    real = {line.player_id: line.minutes for line in box_score.players if line.played}
    rates = {p: rate if p in real else 0.0 for p, rate in real_rates(listed, box_score, weights).items()}
    coach = minutes_value(scaled(real), rates)

    ways = {
        name: frozenset(
            player.player_id
            for player in listed.players
            if (choice(player, chances[player.player_id]) if player.player_id in chances else by_rule(player, 0.0))
        )
        for name, choice in choices.items()
    }
    ways[KNOWN] = frozenset(real)
    # Most ways agree on most games, so each set of players is planned once.
    planned = {available: planned_minutes(plans, listed, available) for available in set(ways.values())}
    rotation = {p.player_id for p in listed.players if (p.minutes or 0) >= ROTATION_MINUTES}
    trials = {}
    for name, available in ways.items():
        minutes = planned[available]
        if minutes is None:
            return None
        trials[name] = ChoiceTrial(
            day=listed.date,
            gain=minutes_value(minutes, rates) - coach,
            absent_share=sum(value for player, value in minutes.items() if player not in real) / TEAM_MINUTES,
            wrong_absences=len((rotation - available) & real.keys()),
            wrong_presences=len((rotation & available) - real.keys()),
        )
    return trials


def planned_minutes(plans: PlanService, listed: GamePlayers, available: frozenset[str]) -> dict[str, float] | None:
    known = [replace(player, availability=float(player.player_id in available)) for player in listed.players]
    plan = plans.plan_with(replace(listed, players=known), PlanRequest()).plan
    return None if plan is None else {item.player_id: float(item.minutes) for item in plan.minutes}


def score_choices(games: list[dict[str, ChoiceTrial]]) -> list[ChoiceScore]:
    """Return the mean of each way to say who plays."""
    days = [trials[RULE].day for trials in games]
    return [
        ChoiceScore(
            name=name,
            games=len(games),
            gain=difference([trials[name].gain for trials in games], days),
            change=difference([trials[name].gain - trials[RULE].gain for trials in games], days),
            absent_share=float(np.mean([trials[name].absent_share for trials in games])),
            absent_share_change=difference(
                [trials[name].absent_share - trials[RULE].absent_share for trials in games], days
            ),
            wrong_absences=float(np.mean([trials[name].wrong_absences for trials in games])),
            wrong_presences=float(np.mean([trials[name].wrong_presences for trials in games])),
        )
        for name in games[0]
    ]
