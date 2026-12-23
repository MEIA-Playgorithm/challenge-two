from dataclasses import replace
from time import perf_counter

from ai.decision.request_cache import RequestCache
from ai.prediction.expected_wins import (
    exact_distribution,
    percentile_interval,
    simulate_wins,
    simulated_distribution,
    standard_deviation,
)
from ai.prediction.horizon_chance_service import HorizonChanceService
from ai.prediction.prediction import (
    ExpectedWins,
    ExpectedWinsGame,
    ExpectedWinsSettings,
    WinsInterval,
    WinsProbability,
)
from ai.training.model_repository import ModelRepository
from config import DataViewSettings
from data.season_service import SeasonService
from errors import GameNotFoundError

INTERVAL_LEVEL = 0.9


class ExpectedWinsService:
    """Give the spread of the wins of a team at the end of the season.

    The wins so far are the real wins before the next game. The win chances of the remaining games come from the
    horizon chance service, which uses only the games before the date of the next game.
    """

    def __init__(
        self,
        settings: ExpectedWinsSettings,
        data_view_settings: DataViewSettings,
        season_service: SeasonService,
        horizon_chance_service: HorizonChanceService,
        model_repository: ModelRepository,
    ) -> None:
        self._settings = settings
        self._view = data_view_settings
        self._season = season_service
        self._chances = horizon_chance_service
        self._models = model_repository
        self._cache: RequestCache[ExpectedWins] = RequestCache()

    def expected_wins(self, team_id: str, game_id: str, target: int | None) -> ExpectedWins:
        """Return the expected wins at the end of the season. The game_id is the next game of the team.

        With a target, the answer also holds the chance of at least that many final wins. The cache holds the answer
        without a target, so a new target costs no new simulation.
        """
        # The version is in the key, so an activated model gives a new answer.
        version = self._models.active_model("game_result").version
        expected = self._cache.get((team_id, game_id, version), lambda: self._expected_wins(team_id, game_id))
        if target is None:
            return expected
        chance = sum(point.exact for point in expected.distribution if point.wins >= target)
        return replace(expected, target_probability=min(chance, 1.0))

    def _expected_wins(self, team_id: str, game_id: str) -> ExpectedWins:
        started = perf_counter()
        season_games = self._season.team_season(team_id).games
        first = next((i for i, game in enumerate(season_games) if game.game_id == game_id), None)
        if first is None:
            raise GameNotFoundError(team_id, game_id, self._view.last_season)
        played, left = season_games[:first], season_games[first:]
        wins_so_far = sum(game.team_score > game.opponent_score for game in played)
        chances = list(self._chances.horizon_chances(team_id, [game.game_id for game in left]))

        exact = exact_distribution(chances)
        simulated_wins = simulate_wins(chances, self._settings.simulations, self._settings.seed)
        simulated = simulated_distribution(simulated_wins, len(left))
        low, high = percentile_interval(simulated_wins, INTERVAL_LEVEL)
        games = [
            ExpectedWinsGame(game.game_id, game.date, game.opponent_id, game.home, chance)
            for game, chance in zip(left, chances, strict=True)
        ]
        return ExpectedWins(
            wins_so_far=wins_so_far,
            games_played=len(played),
            games_left=len(left),
            games=games,
            mean=wins_so_far + sum(chances),
            simulated_mean=wins_so_far + float(simulated_wins.mean()),
            std=standard_deviation(chances),
            interval=WinsInterval(wins_so_far + low, wins_so_far + high),
            distribution=[
                WinsProbability(wins_so_far + wins, exact[wins], simulated[wins]) for wins in range(len(left) + 1)
            ],
            max_difference=max(abs(a - b) for a, b in zip(exact, simulated, strict=True)),
            simulations=self._settings.simulations,
            seed=self._settings.seed,
            seconds=perf_counter() - started,
            # The games are simulated as independent. A strength shift shared by all the games is not modelled.
            sigma=0.0,
            target_probability=None,
        )
