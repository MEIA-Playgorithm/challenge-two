from math import log

from ai.decision.request_cache import RequestCache
from ai.parallel import in_parallel
from ai.prediction.box_score_service import BoxScoreService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction import (
    AvailabilityCounts,
    GameBoxScore,
    GamePlayers,
    GamePredictionError,
    PredictionErrors,
    StatErrors,
)
from ai.prediction.win_chance_service import WinChanceService
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion
from data.season import SeasonGame
from data.season_service import SeasonService

PROBABILITY_CLIP = 1e-15
EXPECTED_TO_PLAY = 0.5


def log_loss(chance: float, *, won: bool) -> float:
    clipped = min(max(chance, PROBABILITY_CLIP), 1 - PROBABILITY_CLIP)
    return -log(clipped) if won else -log(1 - clipped)


def brier(chance: float, *, won: bool) -> float:
    return (chance - float(won)) ** 2


def is_correct(chance: float, *, won: bool) -> bool:
    return (chance >= EXPECTED_TO_PLAY) == won


def stat_errors(players: GamePlayers, box_score: GameBoxScore) -> StatErrors:
    """Return the mean absolute error of the players who played and have a prediction. It is 0 for a game with none."""
    predictions = {player.player_id: player.prediction for player in players.players if player.prediction is not None}
    points = rebounds = assists = 0.0
    count = 0
    for line in box_score.players:
        prediction = predictions.get(line.player_id)
        if not line.played or prediction is None:
            continue
        points += abs(prediction.points - line.points)
        rebounds += abs(prediction.rebounds - line.rebounds)
        assists += abs(prediction.assists - line.assists)
        count += 1
    if count == 0:
        return StatErrors(0.0, 0.0, 0.0, 0)
    return StatErrors(points / count, rebounds / count, assists / count, count)


def availability_counts(players: GamePlayers, box_score: GameBoxScore) -> AvailabilityCounts:
    """Compare the chance to play (50% or more means plays) with the real box score.

    The sample is the listed players and the players who played. A listed player with no line in the box score did
    not play. A player who played and was not listed is a miss: he had no chance to play.
    """
    played_by_player = {line.player_id: line.played for line in box_score.players}
    listed = {player.player_id for player in players.players}
    rated = [
        (player.availability >= EXPECTED_TO_PLAY, played_by_player.get(player.player_id, False))
        for player in players.players
    ]
    rated += [(False, True) for line in box_score.players if line.played and line.player_id not in listed]
    return AvailabilityCounts(
        hits=sum(expected == played for expected, played in rated),
        total=len(rated),
        played=sum(did_play for _, did_play in rated),
    )


class PredictionErrorService:
    """Score the predictions of every game of a team in the last season against the real results.

    Every prediction uses only games on earlier days. The cache keeps the answer of a team for the active model versions,
    so an activated model gives a new answer.
    """

    def __init__(
        self,
        season_service: SeasonService,
        win_chance_service: WinChanceService,
        game_players_service: GamePlayersService,
        box_score_service: BoxScoreService,
        model_repository: ModelRepository,
        cache: RequestCache[PredictionErrors],
    ) -> None:
        self._season = season_service
        self._win_chance = win_chance_service
        self._game_players = game_players_service
        self._box_scores = box_score_service
        self._models = model_repository
        self._cache = cache

    def prediction_errors(self, team_id: str) -> PredictionErrors:
        game_result_model = self._models.active_model("game_result")
        player_model = self._models.active_model("player_performance")
        key = (team_id, game_result_model.version, player_model.version)
        return self._cache.get(key, lambda: self._prediction_errors(team_id, game_result_model, player_model))

    def _prediction_errors(
        self, team_id: str, game_result_model: ModelVersion, player_model: ModelVersion
    ) -> PredictionErrors:
        games = in_parallel(
            lambda game: self._game_error(team_id, game, game_result_model, player_model),
            self._season.team_season(team_id).games,
        )
        return PredictionErrors(team_id, game_result_model.algorithm, player_model.algorithm, games)

    def _game_error(
        self, team_id: str, game: SeasonGame, game_result_model: ModelVersion, player_model: ModelVersion
    ) -> GamePredictionError:
        chance = self._win_chance.win_chance_with(game_result_model, team_id, game.game_id).win_probability
        players = self._game_players.players_with(player_model, team_id, game.game_id)
        box_score = self._box_scores.box_score(team_id, game.game_id)
        won = game.team_score > game.opponent_score
        return GamePredictionError(
            game_id=game.game_id,
            date=game.date,
            opponent_id=game.opponent_id,
            home=game.home,
            win_chance=chance,
            won=won,
            correct=is_correct(chance, won=won),
            log_loss=log_loss(chance, won=won),
            brier=brier(chance, won=won),
            stats=stat_errors(players, box_score),
            availability=availability_counts(players, box_score),
        )
