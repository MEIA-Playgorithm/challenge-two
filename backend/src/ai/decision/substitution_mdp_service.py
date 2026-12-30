"""The substitution order of a game: 1 MDP for each quarter, solved by the decisions service."""

from dataclasses import dataclass
from time import perf_counter

from ai.decision.plan_service import PlanService
from ai.decision.planning import (
    ContextPath,
    GamePlan,
    PlanPlayer,
    PlanRequest,
    PlanResult,
    RotationSettings,
    SubstitutionSettings,
    SubstitutionsResult,
    joining_players,
)
from ai.decision.substitution_states import CONTEXTS, START, blocks_after, quarter_states, runs_after, state_name
from ai.decision.substitution_timeline import Lineup, build_timeline
from ai.decisions_client import DecisionsClient
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import GamePlayer, GamePlayers

QUARTERS = 4
LINEUP_SIZE = 5
GAME_MINUTES = 48
# The context bonus is this share of the predicted assists (playmaking) or rebounds (rebounding).
CONTEXT_BONUS = 0.4


@dataclass(frozen=True)
class QuarterProblem:
    """The MDP of a quarter. budget holds the blocks of each player and timeline the lineups of the fixed order."""

    budget: Lineup
    timeline: tuple[Lineup, ...]
    states: dict[str, dict]


class SubstitutionMdpService:
    """Plan the substitution order of a game from its minutes plan. The minutes of the plan never change."""

    def __init__(
        self,
        rotation_settings: RotationSettings,
        substitution_settings: SubstitutionSettings,
        plan_service: PlanService,
        game_players_service: GamePlayersService,
        decisions_client: DecisionsClient,
    ) -> None:
        self._rotation = rotation_settings
        self._substitution = substitution_settings
        self._plans = plan_service
        self._game_players = game_players_service
        self._decisions = decisions_client

    def substitutions(self, team_id: str, game_id: str, request: PlanRequest) -> SubstitutionsResult:
        """Return the lineups of the MDP for the plan of the request. A problem gives no lineups."""
        game_players = self._game_players.players(team_id, game_id, joining_players(request.locks))
        result = self._plans.plan_with(game_players, request)
        if result.plan is None:
            return self._empty(result.lock_error, None)
        ids = [item.player_id for item in result.plan.minutes]
        started = perf_counter()
        problems = self.quarter_problems(game_players, result, result.plan)
        if problems is None:
            return self._empty(None, "The minutes plan has no timeline: the starters or the blocks do not fit.")
        paths: list[list[Lineup]] = [[] for _ in CONTEXTS]
        expected_value = 0.0
        state_count = 0
        for problem in problems:
            answer = self._decisions.mdp(START, problem.states)
            state_count += len(problem.states)
            # The expected value of the quarter is the one of a balanced start.
            expected_value += answer["values"][state_name(0, problem.budget, (), 0)]
            for context, path in enumerate(paths):
                path.extend(self._follow(answer["policy"], problem.budget, len(problem.timeline), context))
        return SubstitutionsResult(
            lock_error=None,
            error=None,
            block_minutes=self._rotation.block_minutes,
            blocks=self._blocks(),
            contexts=CONTEXTS,
            paths=tuple(
                ContextPath(name, tuple(tuple(ids[i] for i in lineup) for lineup in path))
                for name, path in zip(CONTEXTS, paths, strict=True)
            ),
            expected_value=expected_value,
            states=state_count,
            seconds=perf_counter() - started,
        )

    def quarter_problems(
        self, game_players: GamePlayers, result: PlanResult, plan: GamePlan
    ) -> list[QuarterProblem] | None:
        """Return the MDP of each quarter of a plan, or None when the minutes have no timeline.

        A timeline of the whole game gives the blocks of each player in each quarter.
        """
        ids = [item.player_id for item in plan.minutes]
        starting = {starter.player_id for starter in plan.starters}
        timeline = build_timeline(
            [item.minutes for item in plan.minutes],
            [item.player_id in starting for item in plan.minutes],
            self._rotation.block_minutes,
            LINEUP_SIZE,
            self._rotation.max_consecutive_blocks,
            self._rotation.starter_pattern,
        )
        if timeline is None:
            return None
        values = self._block_values(ids, result.players, game_players.players)
        size = self._blocks() // QUARTERS
        problems = []
        for quarter in range(QUARTERS):
            lineups = tuple(timeline[quarter * size : (quarter + 1) * size])
            budget = tuple(sum(i in lineup for lineup in lineups) for i in range(len(ids)))
            states = quarter_states(
                budget,
                size,
                # The starting five plays the first block of the game.
                lineups[0] if quarter == 0 else (),
                lineups,
                values,
                self._substitution.persistence,
                self._substitution.substitution_cost,
                self._substitution.fatigue,
                self._substitution.order_bonus,
            )
            problems.append(QuarterProblem(budget, lineups, states))
        return problems

    def _block_values(
        self, ids: list[str], planned: tuple[PlanPlayer, ...], players: list[GamePlayer]
    ) -> list[list[float]]:
        """Return the value of each player in a block, for each context.

        It is his value per minute under the priorities of the coach, plus the bonus of the context, times the minutes
        of a block.
        """
        values = {player.player_id: player.value_per_minute for player in planned}
        by_id = {player.player_id: player for player in players}
        bonus = [[0.0, 0.0, 0.0] for _ in ids]
        for index, player_id in enumerate(ids):
            player = by_id[player_id]
            if player.prediction and player.predicted_minutes:
                bonus[index][1] = CONTEXT_BONUS * player.prediction.assists / player.predicted_minutes
                bonus[index][2] = CONTEXT_BONUS * player.prediction.rebounds / player.predicted_minutes
        return [
            [(values[player_id] + bonus[i][context]) * self._rotation.block_minutes for i, player_id in enumerate(ids)]
            for context in range(len(CONTEXTS))
        ]

    def _follow(self, policy: dict[str, str], budget: Lineup, quarter_blocks: int, context: int) -> list[Lineup]:
        """Return the lineups of a quarter when the context stays the same."""
        left = budget
        runs: Lineup = ()
        lineups = []
        for block in range(quarter_blocks):
            lineup = tuple(int(i) for i in policy[state_name(block, left, runs, context)].split())
            left = blocks_after(left, lineup)
            runs = runs_after(runs, lineup, len(budget))
            lineups.append(lineup)
        return lineups

    def _blocks(self) -> int:
        return GAME_MINUTES // self._rotation.block_minutes

    def _empty(self, lock_error: str | None, error: str | None) -> SubstitutionsResult:
        return SubstitutionsResult(
            lock_error=lock_error,
            error=error,
            block_minutes=self._rotation.block_minutes,
            blocks=self._blocks(),
            contexts=CONTEXTS,
            paths=(),
            expected_value=0.0,
            states=0,
            seconds=0.0,
        )
