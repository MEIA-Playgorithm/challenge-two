"""Score the decisions of the app on real games: the minutes plan, the search and the substitution order."""

from dataclasses import dataclass, replace
from datetime import date

import numpy as np
import pandas as pd

from ai.decision.plan_problem import build_limits, plan_items
from ai.decision.plan_service import PlanService
from ai.decision.planning import DecisionSettings, Lock, MinutesSettings, PlanRequest
from ai.decision.rule_plans import rule_minutes
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.evaluation.evaluation import (
    Difference,
    OrderComparison,
    PlanBacktest,
    PlanComparison,
    PriorCheck,
    SearchQuality,
)
from ai.evaluation.exact_plan import best_value
from ai.evaluation.order_value import choices, order_values
from ai.evaluation.real_value import OTHER_PRIORS, minutes_value, real_rates, scaled
from ai.prediction.box_score_service import BoxScoreService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import GameBoxScore, GamePlayers
from ai.training.evidence import SEED, gap_interval

REAL_MINUTES = "real_minutes"
# A gap below this is the rounding of the plan score and not a worse plan.
SAME_SCORE = 0.01


@dataclass(frozen=True)
class GameTrial:
    """What 1 game gave. values holds the value of each other way to share the minutes, by its name.

    prior_gains holds the plan minus the real minutes for the other weights of the predicted rate.

    orders holds the expected value of each substitution order, or nothing when the plan has no timeline.
    """

    day: date
    plan_value: float
    values: dict[str, float]
    prior_gains: dict[int, float]
    minutes_mae: float
    planned_players: int
    real_players: int
    absent_share: float
    gap: float
    seconds: float
    orders: dict[str, float]
    states: int
    choice_states: int


class DecisionBacktest:
    """Plan real games from what was known the day before, then value the minutes with the real production."""

    def __init__(
        self,
        game_players_service: GamePlayersService,
        box_score_service: BoxScoreService,
        plan_service: PlanService,
        substitution_mdp_service: SubstitutionMdpService,
        minutes_settings: MinutesSettings,
        decision_settings: DecisionSettings,
        weights: dict[str, float],
        persistence: float,
    ) -> None:
        self._game_players = game_players_service
        self._box_scores = box_score_service
        self._plans = plan_service
        self._substitutions = substitution_mdp_service
        self._minutes = minutes_settings
        self._decision = decision_settings
        self._weights = weights
        self._persistence = persistence

    def trial(self, team_id: str, game_id: str, *, same_players: bool) -> GameTrial | None:
        """Return the scores of a game, or None when the players allow no plan.

        With same_players, the plan chooses from the players who played, also the ones that the injury report ruled out.
        A game where a player with no prediction played has no fair plan. Without same_players, the plan knows only the
        injury report, and a player who did not play gives nothing.
        """
        game_players = self._game_players.players(team_id, game_id)
        box_score = self._box_scores.box_score(team_id, game_id)
        real = {line.player_id: line.minutes for line in box_score.players if line.played}
        if same_players:
            game_players = as_played(game_players, box_score)
        out: dict[str, Lock] = {player.player_id: "out" for player in game_players.players if not player.availability}
        request = PlanRequest(locks=out)
        result = self._plans.plan_with(game_players, request)
        if result.plan is None or (same_players and not real.keys() <= {player.player_id for player in result.players}):
            return None
        rates = {
            player_id: rate if player_id in real else 0.0
            for player_id, rate in real_rates(game_players, box_score, self._weights).items()
        }

        planned = {item.player_id: float(item.minutes) for item in result.plan.minutes}
        players = list(result.players)
        others = {
            **rule_minutes(players, list(result.plan.starters), set(planned), request.caps, self._minutes),
            REAL_MINUTES: scaled(real),
        }
        best = best_value(
            plan_items(players, out, request.caps, self._minutes, self._decision),
            build_limits(request.max_rotation, self._minutes),
        )
        if best is None:
            return None
        gap = 100 * (best - result.plan.objective) / best
        problems = self._substitutions.quarter_problems(game_players, result, result.plan) or []
        states, choice_states = choices(problems)
        everyone = planned.keys() | real.keys()
        # Without a prior, a planned player with no real second has no rate. He keeps the standard one.
        prior_gains = {}
        for prior in OTHER_PRIORS:
            other = {
                **rates,
                **{k: v for k, v in real_rates(game_players, box_score, self._weights, prior).items() if k in real},
            }
            prior_gains[prior] = minutes_value(planned, other) - minutes_value(others[REAL_MINUTES], other)
        return GameTrial(
            day=game_players.date,
            plan_value=minutes_value(planned, rates),
            values={name: minutes_value(minutes, rates) for name, minutes in others.items()},
            prior_gains=prior_gains,
            minutes_mae=float(
                np.mean([abs(planned.get(player, 0.0) - others[REAL_MINUTES].get(player, 0.0)) for player in everyone])
            ),
            planned_players=len(planned),
            real_players=sum(minutes > 0 for minutes in real.values()),
            absent_share=sum(minutes for player, minutes in planned.items() if player not in real)
            / self._minutes.total,
            gap=max(0.0, gap),
            seconds=result.plan.seconds,
            orders=order_values(problems, self._persistence) if problems else {},
            states=states,
            choice_states=choice_states,
        )


def as_played(game_players: GamePlayers, box_score: GameBoxScore) -> GamePlayers:
    """Return the players with their real availability: 1 for a player who played and 0 for the others."""
    played = {line.player_id for line in box_score.players if line.played}
    return replace(
        game_players,
        players=[replace(player, availability=float(player.player_id in played)) for player in game_players.players],
    )


def difference(values: list[float], days: list[date]) -> Difference:
    """Return the mean and its 95% interval, from random draws of game days with all their games."""
    low, high = gap_interval(np.array(values), pd.Series(days), np.random.default_rng(SEED))
    return Difference(float(np.mean(values)), low, high)


def compare_plans(trials: list[GameTrial], *, same_players: bool) -> PlanBacktest:
    days = [trial.day for trial in trials]
    comparisons = []
    for name in trials[0].values:
        gains = [trial.plan_value - trial.values[name] for trial in trials]
        comparisons.append(PlanComparison(name, difference(gains, days), float(np.mean([gain > 0 for gain in gains]))))
    return PlanBacktest(
        same_players=same_players,
        games=len(trials),
        value=float(np.mean([trial.plan_value for trial in trials])),
        comparisons=comparisons,
        minutes_mae=float(np.mean([trial.minutes_mae for trial in trials])),
        planned_players=float(np.mean([trial.planned_players for trial in trials])),
        real_players=float(np.mean([trial.real_players for trial in trials])),
        absent_share=float(np.mean([trial.absent_share for trial in trials])),
    )


def check_priors(trials: list[GameTrial]) -> list[PriorCheck]:
    days = [trial.day for trial in trials]
    return [
        PriorCheck(prior, difference([trial.prior_gains[prior] for trial in trials], days)) for prior in OTHER_PRIORS
    ]


def score_search(trials: list[GameTrial]) -> SearchQuality:
    gaps = [trial.gap for trial in trials]
    return SearchQuality(
        plans=len(trials),
        mean_gap=float(np.mean(gaps)),
        worst_gap=max(gaps),
        exact_share=float(np.mean([gap < SAME_SCORE for gap in gaps])),
        mean_seconds=float(np.mean([trial.seconds for trial in trials])),
    )


def compare_orders(trials: list[GameTrial]) -> OrderComparison:
    ordered = [trial for trial in trials if trial.orders]
    days = [trial.day for trial in ordered]

    def gain(name: str) -> Difference:
        return difference([100 * (trial.orders["mdp"] / trial.orders[name] - 1) for trial in ordered], days)

    return OrderComparison(
        games=len(ordered),
        fixed_gain=gain("fixed"),
        greedy_gain=gain("greedy"),
        choice_share=sum(trial.choice_states for trial in ordered) / sum(trial.states for trial in ordered),
    )
