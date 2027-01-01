"""How far the coach can trust a plan: the same search again, 10 times."""

from random import Random

from ai.decision.plan_service import PlanService
from ai.decision.planning import PlanChecks, PlanRequest, PlanRuns, joining_players
from ai.parallel import in_parallel
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import GamePlayers

RUNS = 10
SEED = 42


class PlanChecksService:
    def __init__(self, plan_service: PlanService, game_players_service: GamePlayersService) -> None:
        self._plans = plan_service
        self._game_players = game_players_service

    def checks(self, team_id: str, game_id: str, request: PlanRequest) -> PlanChecks:
        """Return the checks of the plan. A request with no plan has 0 in every value."""
        game_players = self._game_players.players(team_id, game_id, joining_players(request.locks))
        result = self._plans.plan_with(game_players, request)
        if result.plan is None:
            return PlanChecks(PlanRuns(0.0, 0.0, 0.0))
        return PlanChecks(self._runs(game_players, request))

    def _runs(self, game_players: GamePlayers, request: PlanRequest) -> PlanRuns:
        """Run the genetic algorithm again, with the players in a different order each time."""
        # Each run has its own random order, so the runs can end in any order.
        results = in_parallel(lambda run: self._plans.plan_with(game_players, request, Random(SEED + run)), range(RUNS))
        values = [result.plan.objective for result in results if result.plan]
        if not values:
            return PlanRuns(0.0, 0.0, 0.0)
        return PlanRuns(
            mean=round(sum(values) / len(values), 2),
            spread=round(max(values) - min(values), 2),
            feasible_share=len(values) / RUNS,
        )
