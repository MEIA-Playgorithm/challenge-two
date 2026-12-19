from time import perf_counter

import numpy as np

from ai.decision.plan_service import PlanService
from ai.decision.planning import (
    ContextPath,
    RotationSettings,
    SubstitutionMdpSettings,
    SubstitutionSettings,
    SubstitutionsResult,
)
from ai.decision.substitution_mdp import CONTEXTS, Lineup, StateLimitError, SubstitutionMdp, build_timeline
from ai.prediction.game_players_service import GamePlayersService

QUARTERS = 4
LINEUP_SIZE = 5
GAME_MINUTES = 48
# The context bonus is this share of the predicted assists (playmaking) or rebounds (rebounding).
CONTEXT_BONUS = 0.4


class SubstitutionMdpService:
    """Plan the substitution order of a game from its minutes plan."""

    def __init__(
        self,
        rotation_settings: RotationSettings,
        substitution_settings: SubstitutionSettings,
        settings: SubstitutionMdpSettings,
        plan_service: PlanService,
        game_players_service: GamePlayersService,
    ) -> None:
        self._rotation = rotation_settings
        self._substitution = substitution_settings
        self._settings = settings
        self._plan_service = plan_service
        self._game_players = game_players_service

    def substitutions(
        self, team_id: str, game_id: str, comparisons: list[list[float]] | None, locks: dict[str, str]
    ) -> SubstitutionsResult:
        """Return the lineups of the MDP for the plan in use. A lock error or a problem gives no lineups."""
        result = self._plan_service.plan(team_id, game_id, comparisons, locks)
        if result.lock_error:
            return self._empty(result.lock_error, None)
        plan = result.plan
        if plan is None or not plan.feasible:
            return self._empty(
                None, result.error or "The minutes plan breaks a limit, so it has no substitution order."
            )
        starting = {starter.player_id for starter in plan.starters}
        predictions = {
            player.player_id: player.prediction
            for player in self._game_players.players(team_id, game_id).players
            if player.prediction is not None
        }
        playing = [(item.player_id, item.minutes) for item in plan.minutes if item.minutes > 0]
        ids = [player_id for player_id, _ in playing]
        started = perf_counter()
        blocks = GAME_MINUTES // self._rotation.block_minutes
        timeline = build_timeline(
            [played for _, played in playing],
            [player_id in starting for player_id in ids],
            blocks,
            self._rotation.block_minutes,
            LINEUP_SIZE,
            self._rotation.max_consecutive_blocks,
        )
        if timeline is None:
            return self._empty(None, "The minutes plan has no timeline: the starters or the blocks do not fit.")
        quarter_blocks = blocks // QUARTERS
        budgets = [
            [
                sum(i in lineup for lineup in timeline[q * quarter_blocks : (q + 1) * quarter_blocks])
                for i in range(len(ids))
            ]
            for q in range(QUARTERS)
        ]
        weights = self._rotation.weights
        base = [
            weights["points"] * predictions[i].points
            + weights["rebounds_total"] * predictions[i].rebounds
            + weights["assists"] * predictions[i].assists
            for i in ids
        ]
        bonus = [
            [0.0] * len(ids),
            [CONTEXT_BONUS * predictions[i].assists for i in ids],
            [CONTEXT_BONUS * predictions[i].rebounds for i in ids],
        ]
        persistence = self._substitution.persistence
        transition = np.full((3, 3), (1 - persistence) / 2)
        np.fill_diagonal(transition, persistence)
        mdp = SubstitutionMdp(
            budgets,
            [player_id in starting for player_id in ids],
            base,
            bonus,
            transition,
            self._substitution.fatigue,
            self._substitution.substitution_cost,
            self._rotation.block_minutes / GAME_MINUTES,
            self._rotation.max_consecutive_blocks,
            self._settings.max_states,
        )
        try:
            expected_value = mdp.value(mdp.initial())
        except StateLimitError:
            return self._empty(None, f"The game has more than {self._settings.max_states} states. The solver stopped.")
        paths = []
        for context, name in enumerate(CONTEXTS):
            _, lineups = mdp.play(mdp.mdp_action, [context] * blocks)
            paths.append(ContextPath(name, self._names(ids, lineups)))
        return SubstitutionsResult(
            lock_error=None,
            error=None,
            block_minutes=self._rotation.block_minutes,
            blocks=blocks,
            contexts=CONTEXTS,
            paths=tuple(paths),
            expected_value=expected_value,
            states=len(mdp.values),
            seconds=perf_counter() - started,
        )

    @staticmethod
    def _names(ids: list[str], lineups: list[Lineup]) -> tuple[tuple[str, ...], ...]:
        return tuple(tuple(ids[i] for i in lineup) for lineup in lineups)

    def _empty(self, lock_error: str | None, error: str | None) -> SubstitutionsResult:
        return SubstitutionsResult(
            lock_error=lock_error,
            error=error,
            block_minutes=self._rotation.block_minutes,
            blocks=GAME_MINUTES // self._rotation.block_minutes,
            contexts=CONTEXTS,
            paths=(),
            expected_value=0.0,
            states=0,
            seconds=0.0,
        )
