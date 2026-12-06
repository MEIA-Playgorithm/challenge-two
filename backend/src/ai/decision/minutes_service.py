from ai.decision.minutes_linear_programming import solve_linear_programming
from ai.decision.minutes_problem import meets_limits, objective
from ai.decision.planning import (
    MinutesLimits,
    MinutesPlan,
    MinutesPlayer,
    MinutesResult,
    MinutesSettings,
    PlayerMinutes,
    RankedPlayer,
    Ranking,
)
from ai.decision.ranking_service import RankingService
from ai.decision.request_cache import RequestCache
from ai.decisions_client import DecisionsClient

# The index of the criteria in RankedPlayer.values.
PRODUCTION = 0
FATIGUE = 1
REST = 2


class MinutesService:
    """Plan the minutes of the players of a game with the exact linear program."""

    def __init__(
        self,
        settings: MinutesSettings,
        ranking_service: RankingService,
        decisions_client: DecisionsClient,
    ) -> None:
        self._settings = settings
        self._ranking_service = ranking_service
        self._decisions = decisions_client
        self._cache: RequestCache[MinutesResult] = RequestCache()

    def minutes(
        self,
        team_id: str,
        game_id: str,
        comparisons: list[list[float]],
        locks: dict[str, str],
    ) -> MinutesResult:
        """Return the plan. A lock error or a problem with no solution gives no plan. The last plans are cached in this process."""
        key = RequestCache.key(team_id, game_id, comparisons, locks)
        return self._cache.get(key, lambda: self._minutes(team_id, game_id, comparisons, locks))

    def _minutes(
        self,
        team_id: str,
        game_id: str,
        comparisons: list[list[float]],
        locks: dict[str, str],
    ) -> MinutesResult:
        ranking = self._ranking_service.ranking(team_id, game_id, comparisons, locks)
        if ranking.lock_error:
            return MinutesResult(ranking.lock_error, None, self._limits())
        ids, players = self._players(ranking, locks)
        solved = solve_linear_programming(self._decisions, players, self._settings)
        if solved is None:
            return MinutesResult(self._infeasible_message(players), None, self._limits())
        minutes, seconds = solved
        plan = MinutesPlan(
            objective=objective(players, minutes),
            seconds=seconds,
            limits_met=meets_limits(players, minutes, self._settings),
            minutes=tuple(PlayerMinutes(player_id, played) for player_id, played in zip(ids, minutes, strict=True)),
        )
        return MinutesResult(None, plan, self._limits())

    def _limits(self) -> MinutesLimits:
        settings = self._settings
        return MinutesLimits(
            total=settings.total,
            min_player=settings.min_player,
            max_player=settings.max_player,
            min_rotation=settings.min_rotation,
            max_rotation=settings.max_rotation,
            max_tired=settings.max_tired,
            min_starter=settings.min_starter,
            step=settings.step,
        )

    def _players(self, ranking: Ranking, locks: dict[str, str]) -> tuple[list[str], list[MinutesPlayer]]:
        """Return the id and the minutes data of each ranked player.

        The value is production * closeness * availability: a doubtful player's minutes count at his chance to play.
        """
        ids = []
        players = []
        for ranked in ranking.players:
            role = self._role(ranked, locks)
            tired = ranked.values[FATIGUE] >= self._settings.tired_fatigue or ranked.values[REST] == 0
            value = ranked.values[PRODUCTION] * ranked.closeness * ranked.availability
            ids.append(ranked.player_id)
            players.append(MinutesPlayer(ranked.player_id, value, tired, role))
        return ids, players

    def _infeasible_message(self, players: list[MinutesPlayer]) -> str:
        can_play = [player for player in players if player.role != "out"]
        tired = sum(player.tired for player in can_play)
        return (
            f"No minutes plan meets the limits: only {len(can_play)} players can play, {tired} are tired "
            f"(cap {self._settings.max_tired} minutes) and the rotation needs {self._settings.min_rotation} to "
            f"{self._settings.max_rotation} players for {self._settings.total} minutes."
        )

    @staticmethod
    def _role(ranked: RankedPlayer, locks: dict[str, str]) -> str:
        if locks.get(ranked.player_id) == "out":
            return "out"
        return "starter" if ranked.starter else "free"
