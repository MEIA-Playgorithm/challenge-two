"""The win chance of a plan: the game result model, moved by the production that the plan adds."""

from dataclasses import dataclass

from ai.decision.plan_service import PlanService
from ai.decision.planning import PlanRequest, PlanResult, PlanScore, joining_players
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import GamePlayers, WinChance
from ai.prediction.win_chance_service import WinChanceService, margin_win_chance
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion
from features.usual_rotation import NOT_PLAYING, usual_production


@dataclass(frozen=True)
class PlanChange:
    """What a plan changes against the players that the model expects.

    production is the one of the plan minus the one of the usual rotation. missing is the recent production of the
    players that the coach takes out, minus the one of the reported players that he brings back.
    """

    production: float
    missing: float = 0.0


def model_weight(model: ModelVersion, feature: str) -> float:
    return dict(zip(model.features, model.model["coefficients"][0], strict=True)).get(feature, 0.0)


def production_weight(model: ModelVersion) -> float:
    """Return the points of margin for 1 unit of production: the coefficient of diff_plan of the game result model."""
    return model_weight(model, "diff_plan")


def margin_change(model: ModelVersion, change: PlanChange) -> float:
    return production_weight(model) * change.production + model_weight(model, "diff_missing") * change.missing


def plan_win_chance(model: ModelVersion, margin: float, change: PlanChange) -> float:
    """Return the win chance of a team with this predicted margin and this plan."""
    return margin_win_chance(model, margin + margin_change(model, change))


def plan_change(game_players: GamePlayers, result: PlanResult) -> PlanChange | None:
    """Return what the plan changes against the model, or None without a plan or a usual rotation.

    Both parts use the value per minute of the player model and the standard weights, so priorities cannot raise them.
    The usual rotation follows the rule of diff_plan. A player who is absent without a report has no price in missing:
    the model counts him as available for both teams, and a price does not predict games better (docs/GAME_PLAN.md).
    """
    values = {p.player_id: p.value_per_minute for p in game_players.players if p.value_per_minute is not None}
    recent = {
        player.player_id: (player.minutes, values[player.player_id] * player.minutes)
        for player in game_players.players
        if player.minutes and player.player_id in values
    }
    reported = {player.player_id for player in game_players.players if player.status in NOT_PLAYING}
    # The model does not know a player that the coach adds, so he is a gain of the plan.
    joined = {player.player_id for player in game_players.players if player.joined}
    usual = usual_production([item for player_id, item in recent.items() if player_id not in reported | joined])
    if result.plan is None or usual is None:
        return None
    # The rule of diff_missing: a player counts with enough games this season, when the player model predicts him.
    known = {p.player_id for p in game_players.players if p.prediction is not None and p.prediction.source == "model"}
    out = {player.player_id for player in result.players if not player.can_start}
    absent = reported | {player.player_id for player in game_players.players if not player.availability}
    missing = {player_id: production for player_id, (_, production) in recent.items() if player_id in known}
    return PlanChange(
        production=sum(values[item.player_id] * item.minutes for item in result.plan.minutes) - usual,
        missing=sum(missing.get(player_id, 0.0) for player_id in out - absent)
        - sum(missing.get(player_id, 0.0) for player_id in reported - out),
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
