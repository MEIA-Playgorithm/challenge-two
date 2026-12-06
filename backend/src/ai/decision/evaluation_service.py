from ai.decision.evaluation import default_five, default_minutes, equal_minutes, plan_margin
from ai.decision.minutes_problem import meets_limits, objective
from ai.decision.minutes_service import FATIGUE, PRODUCTION, REST, MinutesService
from ai.decision.planning import (
    EvaluationPlan,
    EvaluationPlayer,
    EvaluationResult,
    MinutesPlayer,
    MinutesSettings,
    PlayerMinutes,
    RankedPlayer,
)
from ai.decision.ranking_service import RankingService
from ai.decision.request_cache import RequestCache
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.win_chance_service import WinChanceService

CHOSEN = "chosen"
DEFAULT = "default"
EQUAL = "equal"
LABELS = {
    CHOSEN: "Chosen plan",
    DEFAULT: "Default plan",
    EQUAL: "Equal minutes",
}


class EvaluationService:
    """Score the plan in use and 2 default plans with 2 scores: the minutes objective and the lineup margin."""

    def __init__(
        self,
        settings: MinutesSettings,
        minutes_service: MinutesService,
        ranking_service: RankingService,
        game_players_service: GamePlayersService,
        win_chance_service: WinChanceService,
    ) -> None:
        self._settings = settings
        self._minutes_service = minutes_service
        self._ranking_service = ranking_service
        self._game_players = game_players_service
        self._win_chance = win_chance_service
        self._cache: RequestCache[EvaluationResult] = RequestCache()

    def evaluation(
        self,
        team_id: str,
        game_id: str,
        comparisons: list[list[float]],
        locks: dict[str, str],
    ) -> EvaluationResult:
        """Return the 3 plans with their scores. A lock error or a problem gives no plans. The last results are cached in this process."""
        key = RequestCache.key(team_id, game_id, comparisons, locks)
        return self._cache.get(key, lambda: self._evaluation(team_id, game_id, comparisons, locks))

    def _evaluation(
        self,
        team_id: str,
        game_id: str,
        comparisons: list[list[float]],
        locks: dict[str, str],
    ) -> EvaluationResult:
        ranking = self._ranking_service.ranking(team_id, game_id, comparisons, locks)
        if ranking.lock_error:
            return self._empty(ranking.lock_error, None)
        minutes = self._minutes_service.minutes(team_id, game_id, comparisons, locks)
        # The minutes service puts its infeasible message in lock_error. Only the ranking has a real lock error.
        chosen = minutes.plan
        if chosen is None:
            return self._empty(None, minutes.lock_error or "No minutes plan to evaluate.")
        ranked = {player.player_id: player for player in ranking.players}
        # The order of the game players is the order of the browser, so that ties break the same way.
        players = [
            EvaluationPlayer(
                item.player_id,
                item.name,
                item.position,
                item.prediction.points,
                ranked[item.player_id].values[PRODUCTION],
                item.plus_minus_per_48,
            )
            for item in self._game_players.players(team_id, game_id).players
            if item.player_id in ranked and item.prediction is not None
        ]
        out = {player_id for player_id, lock in locks.items() if lock == "out"}
        win_chance = self._win_chance.win_chance(team_id, game_id).win_probability
        chosen_minutes = {item.player_id: item.minutes for item in chosen.minutes}
        starters = {CHOSEN: {i for i, player in enumerate(players) if ranked[player.player_id].starter}}
        starters[DEFAULT] = starters[EQUAL] = set(default_five(players, out))
        plans = {
            CHOSEN: [chosen_minutes[player.player_id] for player in players],
            DEFAULT: default_minutes(players, self._settings, out),
            EQUAL: equal_minutes(players, self._settings, out),
        }
        scored = [self._plan(name, players, ranked, out, starters[name], plans[name], win_chance) for name in plans]
        feasible = [plan for plan in scored if plan.limits_met]
        return EvaluationResult(
            lock_error=None,
            error=None,
            win_chance=win_chance,
            plans=tuple(scored),
            players=tuple(players),
            best_objective=max(feasible, key=lambda plan: plan.objective).plan if feasible else None,
            best_margin=max(feasible, key=lambda plan: plan.margin).plan if feasible else None,
        )

    def _plan(
        self,
        name: str,
        players: list[EvaluationPlayer],
        ranked: dict[str, RankedPlayer],
        out: set[str],
        starters: set[int],
        minutes: list[int],
        win_chance: float,
    ) -> EvaluationPlan:
        """Score one plan. The starters of the plan get the starter role in the limits check."""
        minutes_players = [
            self._minutes_player(
                ranked[player.player_id], "out" if player.player_id in out else self._role(i, starters)
            )
            for i, player in enumerate(players)
        ]
        return EvaluationPlan(
            plan=name,
            label=LABELS[name],
            starters=tuple(players[i].player_id for i in sorted(starters)),
            minutes=tuple(
                PlayerMinutes(player.player_id, played) for player, played in zip(players, minutes, strict=True)
            ),
            objective=objective(minutes_players, minutes),
            margin=plan_margin(players, minutes, win_chance),
            limits_met=meets_limits(minutes_players, minutes, self._settings),
        )

    @staticmethod
    def _role(index: int, starters: set[int]) -> str:
        return "starter" if index in starters else "free"

    def _minutes_player(self, ranked: RankedPlayer, role: str) -> MinutesPlayer:
        """The same value and tired rule as the minutes plan: production * closeness * availability."""
        tired = ranked.values[FATIGUE] >= self._settings.tired_fatigue or ranked.values[REST] == 0
        value = ranked.values[PRODUCTION] * ranked.closeness * ranked.availability
        return MinutesPlayer(ranked.player_id, value, tired, role)

    @staticmethod
    def _empty(lock_error: str | None, error: str | None) -> EvaluationResult:
        return EvaluationResult(lock_error, error, None, (), (), None, None)
