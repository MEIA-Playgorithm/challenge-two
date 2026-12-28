from dataclasses import replace
from time import perf_counter

from ai.decision.request_cache import RequestCache
from ai.prediction.expected_wins import (
    mean_and_deviation,
    percentile_interval,
    simulate_wins,
    simulated_distribution,
    wins_distribution,
)
from ai.prediction.horizon_chance_service import HorizonChanceService
from ai.prediction.prediction import (
    ExpectedWins,
    ExpectedWinsGame,
    ExpectedWinsSettings,
    WinsInterval,
    WinsProbability,
)
from ai.prediction.win_chance_service import margin_win_chance
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion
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
        cache: RequestCache[ExpectedWins],
    ) -> None:
        self._settings = settings
        self._view = data_view_settings
        self._season = season_service
        self._chances = horizon_chance_service
        self._models = model_repository
        self._cache = cache

    def expected_wins(self, team_id: str, game_id: str, target: int | None) -> ExpectedWins:
        """Return the expected wins at the end of the season. The game_id is the next game of the team.

        With a target, the answer also holds the chance of at least that many final wins. The cache holds the answer
        without a target, so a new target costs no new simulation.
        """
        # The version is in the key, so an activated model gives a new answer.
        model = self._models.active_model("game_result")
        expected = self._cache.get(
            (team_id, game_id, model.version), lambda: self._expected_wins(model, team_id, game_id)
        )
        if target is None:
            return expected
        chance = sum(point.exact for point in expected.distribution if point.wins >= target)
        return replace(expected, target_probability=min(chance, 1.0))

    def _expected_wins(self, model: ModelVersion, team_id: str, game_id: str) -> ExpectedWins:
        started = perf_counter()
        season_games = self._season.team_season(team_id).games
        first = next((i for i, game in enumerate(season_games) if game.game_id == game_id), None)
        if first is None:
            raise GameNotFoundError(team_id, game_id, self._view.last_season)
        played, left = season_games[:first], season_games[first:]
        wins_so_far = sum(game.team_score > game.opponent_score for game in played)
        margins = list(self._chances.horizon_margins(model, team_id, [game.game_id for game in left]))

        sigma = model.residual_std[model.targets[0]]
        shift = self._settings.strength_shift
        exact = wins_distribution(margins, sigma, shift)
        mean, deviation = mean_and_deviation(exact)
        simulated_wins = simulate_wins(margins, sigma, shift, self._settings.simulations, self._settings.seed)
        simulated = simulated_distribution(simulated_wins, len(left))
        low, high = percentile_interval(simulated_wins, INTERVAL_LEVEL)
        games = [
            ExpectedWinsGame(game.game_id, game.date, game.opponent_id, game.home, margin_win_chance(model, margin))
            for game, margin in zip(left, margins, strict=True)
        ]
        return ExpectedWins(
            wins_so_far=wins_so_far,
            games_played=len(played),
            games_left=len(left),
            games=games,
            mean=wins_so_far + mean,
            simulated_mean=wins_so_far + float(simulated_wins.mean()),
            std=deviation,
            interval=WinsInterval(wins_so_far + low, wins_so_far + high),
            distribution=[
                WinsProbability(wins_so_far + wins, exact[wins], simulated[wins]) for wins in range(len(left) + 1)
            ],
            max_difference=max(abs(a - b) for a, b in zip(exact, simulated, strict=True)),
            simulations=self._settings.simulations,
            seed=self._settings.seed,
            seconds=perf_counter() - started,
            sigma=shift,
            target_probability=None,
        )
