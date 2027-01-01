"""How much the decisions change when a setting that people chose by hand changes.

A setting that moves the plans a lot deserves care. A setting that moves nothing needs no search for a better value.
"""

from dataclasses import dataclass, replace
from datetime import date

import numpy as np

from ai.decision.plan_service import PlanService
from ai.decision.planning import (
    DecisionSettings,
    GamePlan,
    MinutesSettings,
    PlanRequest,
    RotationSettings,
    SubstitutionSettings,
)
from ai.decision.substitution_mdp_service import LINEUP_SIZE, SubstitutionMdpService
from ai.decisions_client import DecisionsClient
from ai.evaluation.decision_backtest import as_played, difference
from ai.evaluation.evaluation import OrderSensitivity, PlanSensitivity, Sensitivity
from ai.evaluation.order_value import order_values
from ai.evaluation.real_value import minutes_value, real_rates
from ai.prediction.box_score_service import BoxScoreService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.lineup_service import LineupService

# Most settings are tried at half and at double their value. The others have values that say more, such as no bonus.
HALF, DOUBLE = 0.5, 2.0


@dataclass(frozen=True)
class PlannerSettings:
    rotation: RotationSettings
    decision: DecisionSettings
    minutes: MinutesSettings
    substitution: SubstitutionSettings


@dataclass(frozen=True)
class Variant:
    """The settings of the app with 1 setting changed from used to value."""

    setting: str
    used: float
    value: float
    settings: PlannerSettings


@dataclass(frozen=True)
class PlanChange:
    """What a variant changed in the plan of a game: value is the real value of its minutes minus the ones of the app."""

    day: date
    minutes_moved: float
    starters_changed: int
    value: float


@dataclass(frozen=True)
class GameChanges:
    """The changes of 1 game: 1 plan change for each of plan_variants, and 1 MDP gain in % for each of order_variants."""

    plans: list[PlanChange]
    orders: list[dict[str, float]]


def plan_change(day: date, used: GamePlan, other: GamePlan, rates: dict[str, float]) -> PlanChange:
    before, after = ({item.player_id: float(item.minutes) for item in plan.minutes} for plan in (used, other))
    moved = sum(abs(after.get(player, 0) - before.get(player, 0)) for player in before.keys() | after.keys())
    same = {starter.player_id for starter in used.starters} & {starter.player_id for starter in other.starters}
    return PlanChange(
        day=day,
        # A minute that moves leaves 1 player and reaches another one.
        minutes_moved=moved / 2,
        starters_changed=LINEUP_SIZE - len(same),
        value=minutes_value(after, rates) - minutes_value(before, rates),
    )


def plan_variants(base: PlannerSettings) -> list[Variant]:
    """Return the settings of the minutes plan: the weights of the production and the costs of the plan score."""
    variants = []
    for stat in ("rebounds_total", "assists"):
        used = base.rotation.weights[stat]
        for value in (used * HALF, used * DOUBLE):
            rotation = replace(base.rotation, weights={**base.rotation.weights, stat: value})
            variants.append(Variant(f"weight of {stat}", used, value, replace(base, rotation=rotation)))
    # A fit is a share, so double is not possible.
    fits = (0.6, 1.0)
    decision_values = {
        "off_position_fit": fits,
        "starter_bonus": (0.0, base.decision.starter_bonus * DOUBLE),
        "minutes_change_cost": (base.decision.minutes_change_cost * HALF, base.decision.minutes_change_cost * DOUBLE),
    }
    for name, values in decision_values.items():
        used = getattr(base.decision, name)
        for value in values:
            decision = replace(base.decision, **{name: value})
            variants.append(Variant(name, used, value, replace(base, decision=decision)))
    return variants


def order_variants(base: PlannerSettings) -> list[Variant]:
    """Return the settings of the substitution order."""
    used = base.substitution
    changed = {
        # 1/3 is no memory: each context is as likely as the others in the next block.
        "persistence": (1 / 3, 0.9),
        "substitution_cost": (used.substitution_cost * HALF, used.substitution_cost * DOUBLE),
        "fatigue": (0.0, used.fatigue * DOUBLE),
        "order_bonus": (0.0, used.order_bonus * DOUBLE),
    }
    return [
        Variant(name, getattr(used, name), value, replace(base, substitution=replace(used, **{name: value})))
        for name, values in changed.items()
        for value in values
    ]


class SensitivityBacktest:
    """Plan the same real games with other settings. The plans choose from the players who played."""

    def __init__(
        self,
        base: PlannerSettings,
        game_players_service: GamePlayersService,
        box_score_service: BoxScoreService,
        decisions_client: DecisionsClient,
        lineup_service: LineupService,
    ) -> None:
        self._base = base
        self._game_players = game_players_service
        self._box_scores = box_score_service
        self._decisions = decisions_client
        self._lineups = lineup_service

    def changes(self, team_id: str, game_id: str) -> GameChanges | None:
        """Return the change of each variant in a game, or None when a variant has no plan or no timeline."""
        box_score = self._box_scores.box_score(team_id, game_id)
        game_players = as_played(self._game_players.players(team_id, game_id), box_score)
        plans = self._plan_service(self._base)
        used = plans.plan_with(game_players, PlanRequest())
        if used.plan is None:
            return None
        rates = real_rates(game_players, box_score, self._base.rotation.weights)
        plan_changes = []
        for variant in plan_variants(self._base):
            other = self._plan_service(variant.settings).plan_with(game_players, PlanRequest()).plan
            if other is None:
                return None
            plan_changes.append(plan_change(game_players.date, used.plan, other, rates))
        order_gains = []
        for variant in order_variants(self._base):
            service = SubstitutionMdpService(
                variant.settings.rotation, variant.settings.substitution, plans, self._game_players, self._decisions
            )
            problems = service.quarter_problems(game_players, used, used.plan)
            if not problems:
                return None
            values = order_values(problems, variant.settings.substitution.persistence)
            order_gains.append({name: 100 * (values["mdp"] / values[name] - 1) for name in ("fixed", "greedy")})
        return GameChanges(plan_changes, order_gains)

    def _plan_service(self, settings: PlannerSettings) -> PlanService:
        return PlanService(
            settings.rotation, settings.decision, settings.minutes, self._game_players, self._decisions, self._lineups
        )


def summarize(base: PlannerSettings, games: list[GameChanges]) -> Sensitivity:
    """Return the mean change of each variant over the games."""
    plans = [
        PlanSensitivity(
            setting=variant.setting,
            used=variant.used,
            value=variant.value,
            minutes_moved=float(np.mean([change.minutes_moved for change in changes])),
            starters_changed=float(np.mean([change.starters_changed for change in changes])),
            difference=difference([change.value for change in changes], [change.day for change in changes]),
        )
        for variant, changes in zip(plan_variants(base), zip(*(game.plans for game in games), strict=True), strict=True)
    ]
    orders = [
        OrderSensitivity(
            setting=variant.setting,
            used=variant.used,
            value=variant.value,
            fixed_gain=float(np.mean([gain["fixed"] for gain in gains])),
            greedy_gain=float(np.mean([gain["greedy"] for gain in gains])),
        )
        for variant, gains in zip(order_variants(base), zip(*(game.orders for game in games), strict=True), strict=True)
    ]
    return Sensitivity(len(games), plans, orders)
