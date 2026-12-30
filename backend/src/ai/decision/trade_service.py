"""Plan a game with the players of the team, then with the players after a trade with the opponent."""

from dataclasses import replace

from ai.decision.plan_service import PlanService
from ai.decision.planning import PlanRequest
from ai.decision.priorities import ProfileName, Weights
from ai.decision.trade import TradeResult
from ai.prediction.game_players_service import GamePlayersService
from ai.training.model_repository import ModelRepository
from errors import InvalidDataError


class TradeService:
    def __init__(
        self, plan_service: PlanService, game_players_service: GamePlayersService, model_repository: ModelRepository
    ) -> None:
        self._plans = plan_service
        self._game_players = game_players_service
        self._models = model_repository

    def trade(
        self, team_id: str, game_id: str, send: list[str], receive: list[str], profile: ProfileName | Weights
    ) -> TradeResult:
        """Return both plans. A received player keeps his predictions, his injury status and his days of rest."""
        if not send and not receive:
            raise InvalidDataError("Choose at least 1 player to send or to receive.")
        model = self._models.active_model("player_performance")
        ours = self._game_players.players_with(model, team_id, game_id)
        opponent_id = self._game_players.opponent_id(team_id, game_id)
        theirs = self._game_players.players_with(model, opponent_id, game_id)
        for player_ids, roster, team in ((send, ours, "your team"), (receive, theirs, "the opponent")):
            unknown = sorted(set(player_ids) - {player.player_id for player in roster.players})
            if unknown:
                raise InvalidDataError(f"Players not in {team}: {', '.join(unknown)}.")

        kept = [player for player in ours.players if player.player_id not in send]
        received = [player for player in theirs.players if player.player_id in receive]
        request = PlanRequest(profile=profile)
        before = self._plans.plan_with(ours, request)
        after = self._plans.plan_with(replace(ours, players=kept + received), request, other_team_id=opponent_id)
        value_change = None
        if before.plan and after.plan:
            value_change = round(after.plan.objective - before.plan.objective, 2)
        return TradeResult(before, after, value_change)
