from time import perf_counter

import numpy as np

from ai.decision.minutes_service import MinutesService
from ai.decision.planning import (
    ContextPath,
    PolicyValue,
    RotationSettings,
    SimulatedGain,
    SubstitutionMdpSettings,
    SubstitutionSettings,
    SubstitutionsResult,
)
from ai.decision.ranking_service import RankingService
from ai.decision.substitution_mdp import CONTEXTS, Lineup, StateLimitError, SubstitutionMdp, build_timeline
from ai.prediction.game_players_service import GamePlayersService

QUARTERS = 4
LINEUP_SIZE = 5
GAME_MINUTES = 48
# The context bonus is this share of the predicted assists (playmaking) or rebounds (rebounding).
CONTEXT_BONUS = 0.4
LABELS = {
    "mdp": "Markov decision process",
    "fixed": "Fixed timeline",
    "greedy": "Greedy block",
}
INTERVAL_Z = 1.96


class SubstitutionMdpService:
    """Plan the substitution order of a game from its minutes plan, and compare 3 policies."""

    def __init__(
        self,
        rotation_settings: RotationSettings,
        substitution_settings: SubstitutionSettings,
        settings: SubstitutionMdpSettings,
        minutes_service: MinutesService,
        ranking_service: RankingService,
        game_players_service: GamePlayersService,
    ) -> None:
        self._rotation = rotation_settings
        self._substitution = substitution_settings
        self._settings = settings
        self._minutes_service = minutes_service
        self._ranking_service = ranking_service
        self._game_players = game_players_service

    def substitutions(
        self,
        team_id: str,
        game_id: str,
        comparisons: list[list[float]],
        locks: dict[str, str],
    ) -> SubstitutionsResult:
        """Return the 3 policies for the minutes plan in use. A lock error or a problem gives no policies."""
        minutes = self._minutes_service.minutes(team_id, game_id, comparisons, locks)
        if minutes.lock_error:
            return self._empty(minutes.lock_error, None)
        plan = minutes.plan
        if plan is None:
            return self._empty(None, "No minutes plan to order.")
        # The minutes service ranks the same request. Its cache makes this call cheap.
        ranking = self._ranking_service.ranking(team_id, game_id, comparisons, locks)
        starter = {player.player_id: player.starter for player in ranking.players}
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
            [starter[player_id] for player_id in ids],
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
            [starter[i] for i in ids],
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
            mdp.value(mdp.initial())
        except StateLimitError:
            return self._empty(None, f"The game has more than {self._settings.max_states} states. The solver stopped.")
        fixed_policy = mdp.fixed_action(timeline)
        policies = {"mdp": mdp.mdp_action, "fixed": fixed_policy, "greedy": mdp.greedy_action}
        values = tuple(PolicyValue(name, LABELS[name], mdp.expected(choose)) for name, choose in policies.items())
        gain = self._simulated_gain(mdp, fixed_policy, transition)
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
            policies=values,
            simulated_gain=gain,
            paths=tuple(paths),
            fixed=self._names(ids, timeline),
            states=len(mdp.values),
            seconds=perf_counter() - started,
        )

    def _simulated_gain(self, mdp: SubstitutionMdp, fixed_policy, transition: np.ndarray) -> SimulatedGain:
        """Play the mdp and the fixed policies on the same random context paths. Return mdp minus fixed."""
        rng = np.random.default_rng(self._settings.seed)
        differences = []
        for _ in range(self._settings.paths):
            contexts = [0]
            for _ in range(mdp.horizon - 1):
                contexts.append(int(rng.choice(len(CONTEXTS), p=transition[contexts[-1]])))
            mdp_total, _ = mdp.play(mdp.mdp_action, contexts)
            fixed_total, _ = mdp.play(fixed_policy, contexts)
            differences.append(mdp_total - fixed_total)
        mean = float(np.mean(differences))
        half = (
            INTERVAL_Z * float(np.std(differences, ddof=1)) / len(differences) ** 0.5 if len(differences) > 1 else 0.0
        )
        return SimulatedGain(mean, mean - half, mean + half, len(differences))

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
            policies=(),
            simulated_gain=SimulatedGain(0.0, 0.0, 0.0, 0),
            paths=(),
            fixed=(),
            states=0,
            seconds=0.0,
        )
