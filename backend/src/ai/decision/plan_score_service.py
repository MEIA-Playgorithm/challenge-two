"""The win chance of a plan: the game result model, moved by the value of the players that the plan adds."""

from dataclasses import dataclass
from statistics import linear_regression

from ai.decision.plan_service import PlanService
from ai.decision.planning import PlanPlayer, PlanRequest, PlanResult, PlanScore, joining_players
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import GamePlayer, GamePlayers, WinChance
from ai.prediction.win_chance_service import WinChanceService, margin_win_chance
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion
from features.player_value import lineup_value, usual_value
from features.usual_rotation import LINEUP_PLAYERS, TEAM_MINUTES, is_absent, usual_production


@dataclass(frozen=True)
class PlanChange:
    """What a plan changes against the usual rotation that the model expects.

    value is in points of margin (features/player_value.py) and moves the win chance. production is the team production.
    """

    value: float
    production: float = 0.0


def value_weight(model: ModelVersion) -> float:
    """Return the points of margin for 1 point of lineup value: the coefficient of diff_lineup_value.

    A version from before this input has no weight for it, so a plan does not move its win chance. Train the model again.
    """
    return dict(zip(model.features, model.model["coefficients"][0], strict=True)).get("diff_lineup_value", 0.0)


def margin_change(model: ModelVersion, change: PlanChange) -> float:
    return value_weight(model) * change.value


def plan_win_chance(model: ModelVersion, margin: float, change: PlanChange) -> float:
    """Return the win chance of a team with this predicted margin and this plan."""
    return margin_win_chance(model, margin + margin_change(model, change))


def plan_value(result: PlanResult) -> float | None:
    """Return the value of the minutes of a plan, in points of margin, or None without a plan."""
    if result.plan is None:
        return None
    values = {player.player_id: player.margin_value for player in result.players}
    return lineup_value([(item.minutes, values[item.player_id]) for item in result.plan.minutes])


def production_price(model: ModelVersion, players: tuple[PlanPlayer, ...]) -> float:
    """Return the points of margin of 1 unit of production, for these players.

    The model has no price for the production. This is the slope of the line through the value and the production per
    minute of the players: how much more a player is worth when he produces 1 unit more.
    """
    rates = [player.value_per_minute for player in players]
    if len(set(rates)) < 2:
        return 0.0
    return value_weight(model) * linear_regression(rates, [p.margin_value / TEAM_MINUTES for p in players]).slope


def expected_players(game_players: GamePlayers) -> list[GamePlayer]:
    """Return the players that the win model counts on.

    The model does not know a player that the coach adds, so he is a gain of the plan. It does not know the players who
    fill a short squad either (player_description.fill_short_squad). With fewer than 5 others, the model has no value
    for the team, and they count.
    """
    counted = [p for p in game_players.players if p.minutes and p.availability > 0 and not p.joined]
    sure = [p for p in counted if not is_absent(p.status, p.missed_games, p.play_chance)]
    return sure if len(sure) >= LINEUP_PLAYERS else counted


def plan_change(game_players: GamePlayers, result: PlanResult) -> PlanChange | None:
    """Return what the plan changes against the model, or None without a plan or a usual rotation.

    The usual rotation follows the rule of diff_lineup_value: the players that the model counts on, with their recent
    minutes. So a player who does not play costs the difference between him and the ones who take his minutes.
    The priorities of the coach change no value, so they cannot raise the win chance of the same minutes.
    """
    expected = expected_players(game_players)
    usual = usual_value([(p.minutes, p.margin_value) for p in expected if p.minutes and p.margin_value is not None])
    rates = {p.player_id: p.value_per_minute for p in game_players.players if p.value_per_minute is not None}
    produced = usual_production(
        [(p.minutes, rates[p.player_id] * p.minutes) for p in expected if p.minutes and p.player_id in rates]
    )
    planned = plan_value(result)
    if result.plan is None or planned is None or usual is None or produced is None:
        return None
    return PlanChange(
        value=planned - usual,
        production=sum(rates[item.player_id] * item.minutes for item in result.plan.minutes) - produced,
    )


class PlanScoreService:
    def __init__(
        self,
        plan_service: PlanService,
        game_players_service: GamePlayersService,
        win_chance_service: WinChanceService,
        model_repository: ModelRepository,
    ) -> None:
        self._plans = plan_service
        self._game_players = game_players_service
        self._win_chance = win_chance_service
        self._models = model_repository

    def score(self, team_id: str, game_id: str, request: PlanRequest) -> PlanScore:
        model = self._models.active_model("game_result")
        win = self._win_chance.win_chance_with(model, team_id, game_id)
        return self.score_with(
            model, win, self._game_players.players(team_id, game_id, joining_players(request.locks)), request
        )

    def score_with(
        self, model: ModelVersion, win: WinChance, game_players: GamePlayers, request: PlanRequest
    ) -> PlanScore:
        """Score a plan with the model, the win chance and the players that the caller has read."""
        result = self._plans.plan_with(game_players, request)
        change = plan_change(game_players, result)
        if change is None:
            return PlanScore(request, result, 0.0, 0.0, None)
        points = margin_change(model, change)
        chance = plan_win_chance(model, win.margin, change)
        return PlanScore(request, result, round(change.production, 2), round(points, 2), round(chance, 3))
