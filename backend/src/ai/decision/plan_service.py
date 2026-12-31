"""The starting five and the minutes of a game, chosen by the genetic algorithm of the decisions service.

The backend owns the basketball rules. It turns each player into an item with options, and the service chooses 1
option for each item.
"""

from dataclasses import replace
from random import Random
from time import perf_counter

from ai.decision.plan_problem import (
    build_limits,
    build_player,
    lock_problem,
    plan_items,
    read_choices,
    with_margin_edge,
)
from ai.decision.planning import (
    DecisionSettings,
    GamePlan,
    Lock,
    MinutesSettings,
    PlanLimits,
    PlanPlayer,
    PlanRequest,
    PlanResult,
    RotationSettings,
    joining_players,
)
from ai.decision.priorities import priority_weights
from ai.decision.rule_plans import score_rule_plans
from ai.decisions_client import DecisionsClient
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.lineup_service import LineupService
from ai.prediction.prediction import GamePlayers

NO_PLAN = "The genetic algorithm found no plan that meets every limit. Free a lock or allow more players."


class PlanService:
    """Plan the starting five and the minutes of the players of a game with the genetic algorithm."""

    def __init__(
        self,
        rotation_settings: RotationSettings,
        decision_settings: DecisionSettings,
        minutes_settings: MinutesSettings,
        game_players_service: GamePlayersService,
        decisions_client: DecisionsClient,
        lineup_service: LineupService,
    ) -> None:
        self._rotation = rotation_settings
        self._decision = decision_settings
        self._minutes = minutes_settings
        self._game_players = game_players_service
        self._decisions = decisions_client
        self._lineups = lineup_service

    def plan(self, team_id: str, game_id: str, request: PlanRequest) -> PlanResult:
        return self.plan_with(self._game_players.players(team_id, game_id, joining_players(request.locks)), request)

    def plan_with(
        self,
        game_players: GamePlayers,
        request: PlanRequest,
        shuffle: Random | None = None,
        *,
        average_game: bool = False,
    ) -> PlanResult:
        """Return the plan of the players that the caller has read. A problem gives a lock error and no plan.

        shuffle changes the order of the items, so the genetic algorithm searches in a different way. average_game
        plans for no game in particular, as in a trade: the starting-five coefficients do not count.
        """
        # A player who does not play (availability 0) or who rests (a cap of 0) is out. A lock of the coach on him wins.
        out: dict[str, Lock] = {
            player.player_id: "out"
            for player in game_players.players
            if not player.availability or request.caps.get(player.player_id) == 0
        }
        locks = {**out, **request.locks}
        weights = priority_weights(self._rotation.weights, request.profile)
        coefficients = {} if average_game else self._lineups.coefficients(game_players.team_id, game_players.game_id)
        built = (
            build_player(player, locks.get(player.player_id), weights, coefficients.get(player.player_id))
            for player in game_players.players
        )
        known = with_margin_edge([player for player in built if player is not None], locks)
        players = sorted(known, key=lambda p: -p.value_per_minute)

        problem = lock_problem(players, replace(request, locks=locks), self._minutes)
        if problem:
            return self._no_plan(problem, game_players, players, request)

        items = plan_items(players, locks, request.caps, self._minutes, self._decision)
        if shuffle:
            shuffle.shuffle(items)
        started = perf_counter()
        answer = self._decisions.genetic_algorithm(items, build_limits(request.max_rotation, self._minutes))
        seconds = perf_counter() - started
        if not answer["feasible"]:
            return self._no_plan(NO_PLAN, game_players, players, request)

        starters, minutes = read_choices(players, answer["choices"])
        plan = GamePlan(
            starters=tuple(starters),
            minutes=tuple(minutes),
            objective=round(answer["value"], 2),
            feasible=True,
            seconds=seconds,
            history=tuple(answer["history"]),
        )
        rule_plans = score_rule_plans(
            players,
            starters,
            {item.player_id for item in minutes},
            request.caps,
            self._minutes,
            self._decision,
        )
        return PlanResult(None, game_players.model_versions, tuple(players), plan, self._limits(request), rule_plans)

    def _no_plan(
        self, problem: str, game_players: GamePlayers, players: list[PlanPlayer], request: PlanRequest
    ) -> PlanResult:
        return PlanResult(problem, game_players.model_versions, tuple(players), None, self._limits(request), ())

    def _limits(self, request: PlanRequest) -> PlanLimits:
        settings = self._minutes
        return PlanLimits(
            total=settings.total,
            min_player=settings.min_player,
            max_player=settings.max_player,
            min_rotation=settings.min_rotation,
            max_rotation=request.max_rotation,
            max_tired=settings.max_tired,
            min_starter=settings.min_starter,
            step=settings.step,
        )
