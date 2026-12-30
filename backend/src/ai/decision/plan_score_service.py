"""The win chance of a plan: the game result model, moved by the production that the plan adds."""

from ai.decision.plan_service import PlanService
from ai.decision.planning import PlanRequest, PlanResult, PlanScore
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import GamePlayers, WinChance
from ai.prediction.win_chance_service import WinChanceService, margin_win_chance
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion
from features.usual_rotation import NOT_PLAYING, usual_production


def production_weight(model: ModelVersion) -> float:
    """Return the points of margin for 1 unit of production: the coefficient of diff_plan of the game result model."""
    return dict(zip(model.features, model.model["coefficients"][0], strict=True)).get("diff_plan", 0.0)


def plan_win_chance(model: ModelVersion, margin: float, change: float) -> float:
    """Return the win chance when a plan adds this production to a team with this predicted margin."""
    return margin_win_chance(model, margin + production_weight(model) * change)


def production_change(game_players: GamePlayers, result: PlanResult) -> float | None:
    """Return the standard production of the plan minus the one of the usual rotation, or None without both.

    Both use the value per minute of the player model and the standard weights, so priorities cannot raise it. The usual
    rotation follows the rule of diff_plan, so a player who is absent without a report lowers the win chance.
    """
    values = {p.player_id: p.value_per_minute for p in game_players.players if p.value_per_minute is not None}
    usual = usual_production(
        [
            (player.minutes, values[player.player_id] * player.minutes)
            for player in game_players.players
            if player.status not in NOT_PLAYING and player.minutes and player.player_id in values
        ]
    )
    if result.plan is None or usual is None:
        return None
    return sum(values[item.player_id] * item.minutes for item in result.plan.minutes) - usual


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
        return self.score_with(model, win, self._game_players.players(team_id, game_id), request)

    def score_with(
        self, model: ModelVersion, win: WinChance, game_players: GamePlayers, request: PlanRequest
    ) -> PlanScore:
        """Score a plan with the model, the win chance and the players that the caller has read."""
        result = self._plans.plan_with(game_players, request)
        change = production_change(game_players, result)
        if change is None:
            return PlanScore(request, result, 0.0, 0.0, None)
        margin_change = production_weight(model) * change
        chance = plan_win_chance(model, win.margin, change)
        return PlanScore(request, result, round(change, 2), round(margin_change, 2), round(chance, 3))
