"""How far the coach can trust a plan: the same search again, and the plan without each doubtful player."""

from dataclasses import replace
from random import Random

from ai.decision.plan_service import PlanService
from ai.decision.planning import Contingency, PlanChecks, PlanRequest, PlanResult, PlanRuns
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
        game_players = self._game_players.players(team_id, game_id)
        result = self._plans.plan_with(game_players, request)
        if result.plan is None:
            return PlanChecks(PlanRuns(0.0, 0.0, 0.0), ())
        return PlanChecks(self._runs(game_players, request), self._contingencies(game_players, request, result))

    def _runs(self, game_players: GamePlayers, request: PlanRequest) -> PlanRuns:
        """Run the genetic algorithm again, with the players in a different order each time."""
        shuffle = Random(SEED)
        results = [self._plans.plan_with(game_players, request, shuffle) for _ in range(RUNS)]
        values = [result.plan.objective for result in results if result.plan]
        if not values:
            return PlanRuns(0.0, 0.0, 0.0)
        return PlanRuns(
            mean=round(sum(values) / len(values), 2),
            spread=round(max(values) - min(values), 2),
            feasible_share=len(values) / RUNS,
        )

    def _contingencies(
        self, game_players: GamePlayers, request: PlanRequest, result: PlanResult
    ) -> tuple[Contingency, ...]:
        """Plan the game again without each Questionable player of the plan."""
        if result.plan is None:
            return ()
        questionable = {player.player_id for player in game_players.players if player.status == "Questionable"}
        contingencies = []
        for item in result.plan.minutes:
            if item.player_id not in questionable:
                continue
            without = self._plans.plan_with(
                game_players, replace(request, locks={**request.locks, item.player_id: "out"})
            )
            if without.plan:
                change = without.plan.objective - result.plan.objective
                contingencies.append(Contingency(item.player_id, round(change, 2)))
        return tuple(contingencies)
