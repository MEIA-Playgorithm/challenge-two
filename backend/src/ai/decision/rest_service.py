"""Who plays and who rests in the next games of a team, as a 0/1 linear program.

The value of a player is production times TOPSIS closeness times availability, as in the plan of the game. A game
weighs more when its win chance is close to 50%, so the plan saves players for the close games.
"""

from datetime import timedelta

from ai.decision.planning import (
    MinutesSettings,
    RankedPlayer,
    RestGame,
    RestPlanSettings,
    RestPlayer,
    RestPlayerPlan,
    RestResult,
    RestSettings,
)
from ai.decision.ranking_service import FATIGUE, PRODUCTION, REST, YOUTH, YOUTH_BASE, RankingService
from ai.decision.request_cache import RequestCache
from ai.decision.rest_problem import (
    back_to_back_rests,
    baseline_plan,
    meets_rules,
    rest_objective,
    solve_rest_plan,
)
from ai.decisions_client import DecisionsClient
from ai.prediction.horizon_chance_service import HorizonChanceService
from config import DataViewSettings
from data.season_service import SeasonService
from errors import GameNotFoundError

STARTERS = 5


class RestService:
    """Plan who plays and who rests in the next games of a team, with a 0/1 linear program."""

    def __init__(
        self,
        settings: RestSettings,
        minutes_settings: MinutesSettings,
        data_view_settings: DataViewSettings,
        season_service: SeasonService,
        horizon_chance_service: HorizonChanceService,
        ranking_service: RankingService,
        decisions_client: DecisionsClient,
    ) -> None:
        self._settings = settings
        self._minutes = minutes_settings
        self._view = data_view_settings
        self._season = season_service
        self._chances = horizon_chance_service
        self._ranking_service = ranking_service
        self._decisions = decisions_client
        self._cache: RequestCache[RestResult] = RequestCache()

    def rest(
        self, team_id: str, game_id: str, comparisons: list[list[float]] | None, locks: dict[str, str]
    ) -> RestResult:
        """Return the rest plan. A lock error gives no plan. The last plans are cached in this process."""
        matrix = comparisons or self._ranking_service.default_comparisons()
        key = (team_id, game_id, tuple(tuple(row) for row in matrix), tuple(sorted(locks.items())))
        return self._cache.get(key, lambda: self._rest(team_id, game_id, matrix, locks))

    def _rest(self, team_id: str, game_id: str, comparisons: list[list[float]], locks: dict[str, str]) -> RestResult:
        games = self._games(team_id, game_id)
        ranking = self._ranking_service.ranking(team_id, game_id, comparisons)
        problem = self._lock_problem(ranking.players, locks)
        if problem:
            return RestResult(problem, None, games, (), None, None, 0, 0.0, self._plan_settings())
        players = [self._player(ranked, locks) for ranked in ranking.players]
        weights = [game.weight for game in games]
        back_to_back = [game.back_to_back for game in games]
        low, high = self._minutes.min_rotation, self._minutes.max_rotation
        plays, seconds = solve_rest_plan(self._decisions, players, weights, back_to_back, low, high)
        if plays is None:
            plans = self._plans(ranking.players, players, [])
            error = self._infeasible_message(players)
            return RestResult(None, error, games, plans, None, None, 0, seconds, self._plan_settings())
        base = baseline_plan(players, back_to_back, high)
        baseline = (
            rest_objective(players, weights, base) if meets_rules(players, back_to_back, low, high, base) else None
        )
        return RestResult(
            None,
            None,
            games,
            self._plans(ranking.players, players, plays),
            rest_objective(players, weights, plays),
            baseline,
            back_to_back_rests(players, back_to_back, plays),
            seconds,
            self._plan_settings(),
        )

    def _lock_problem(self, ranked: tuple[RankedPlayer, ...], locks: dict[str, str]) -> str | None:
        ids = {player.player_id for player in ranked}
        for player_id, lock in locks.items():
            if lock == "starter" and player_id not in ids:
                return f"Player {player_id} is locked but has no prediction for this game."
        starters = sum(lock == "starter" for lock in locks.values())
        if starters > STARTERS:
            return f"Too many starters locked: {starters}. The starting five has {STARTERS}."
        available = sum(1 for player in ranked if locks.get(player.player_id) != "out")
        if available < self._minutes.min_rotation:
            return f"Only {available} players are available. The rotation needs at least {self._minutes.min_rotation}."
        return None

    def _plan_settings(self) -> RestPlanSettings:
        return RestPlanSettings(
            games=self._settings.games,
            load_age=self._settings.load_age,
            base_weight=self._settings.base_weight,
            min_rotation=self._minutes.min_rotation,
            max_rotation=self._minutes.max_rotation,
        )

    def _games(self, team_id: str, game_id: str) -> tuple[RestGame, ...]:
        """Return the next game and the games after it. Near the end of the season the horizon is shorter."""
        season_games = self._season.team_season(team_id).games
        first = next((i for i, game in enumerate(season_games) if game.game_id == game_id), None)
        if first is None:
            raise GameNotFoundError(team_id, game_id, self._view.last_season)
        horizon = season_games[first : first + self._settings.games]
        chances = self._chances.horizon_chances(team_id, [game.game_id for game in horizon])
        games = []
        for i, (game, chance) in enumerate(zip(horizon, chances, strict=True)):
            back_to_back = i > 0 and game.date - horizon[i - 1].date == timedelta(days=1)
            weight = 4 * chance * (1 - chance) + self._settings.base_weight
            games.append(RestGame(game.game_id, game.date, game.opponent_id, game.home, back_to_back, chance, weight))
        return tuple(games)

    def _player(self, ranked: RankedPlayer, locks: dict[str, str]) -> RestPlayer:
        """The value is production * closeness * availability, as in the plan of the game."""
        value = ranked.values[PRODUCTION] * ranked.closeness * ranked.availability
        tired, old = self._reasons(ranked)
        return RestPlayer(ranked.player_id, value, tired or old, locks.get(ranked.player_id, "free"))

    def _reasons(self, ranked: RankedPlayer) -> tuple[bool, bool]:
        """Return whether the player is tired and whether he is old, at the next game."""
        tired = ranked.values[FATIGUE] >= self._minutes.tired_fatigue or ranked.values[REST] == 0
        # The ranking gives youth as 40 minus the age. A player with no known age counts as 27.
        old = YOUTH_BASE - ranked.values[YOUTH] >= self._settings.load_age
        return tired, old

    def _plans(
        self, ranked: tuple[RankedPlayer, ...], players: list[RestPlayer], plays: list[list[bool]]
    ) -> tuple[RestPlayerPlan, ...]:
        plans = []
        for i, (rank, player) in enumerate(zip(ranked, players, strict=True)):
            tired, old = self._reasons(rank)
            reason = {(True, True): "tired and age", (True, False): "tired", (False, True): "age"}.get((tired, old))
            row = tuple(plays[i]) if plays else ()
            plans.append(
                RestPlayerPlan(
                    player.player_id, rank.name, rank.position, player.value, player.load_managed, reason, row
                )
            )
        return tuple(sorted(plans, key=lambda plan: plan.value, reverse=True))

    def _infeasible_message(self, players: list[RestPlayer]) -> str:
        can_play = [player for player in players if player.role != "out"]
        starters = sum(player.role == "starter" for player in players)
        managed = sum(player.load_managed for player in can_play)
        return (
            f"No rest plan meets the limits: only {len(can_play)} players can play, {starters} are locked as starters "
            f"and {managed} are load-managed (at most 1 game of each back-to-back). "
            f"Each game needs {self._minutes.min_rotation} to {self._minutes.max_rotation} players."
        )
