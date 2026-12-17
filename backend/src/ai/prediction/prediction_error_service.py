from math import log

from ai.ml_client import MlClient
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

    Every prediction uses only games on earlier days. The result is built on each call, so a retrained model is used.
    """

    def __init__(
        self,
        season_service: SeasonService,
        win_chance_service: WinChanceService,
        game_players_service: GamePlayersService,
        ml_client: MlClient,
    ) -> None:
        self._season = season_service
        self._win_chance = win_chance_service
        self._game_players = game_players_service
        self._ml = ml_client

    def prediction_errors(self, team_id: str) -> PredictionErrors:
        season_games = self._season.team_season(team_id).games
        game_result_model = self._ml.get_model("game_result")
        player_model = self._ml.get_model("player_performance")
        availability_model = self._ml.get_model("availability")
        minutes_model = self._ml.get_model("player_minutes")
        game_result_technique = ""
        player_technique = ""
        games = []
        for game in season_games:
            chance = self._win_chance.win_chance_with(game_result_model, team_id, game.game_id)
            players = self._game_players.players_with(
                player_model, availability_model, minutes_model, team_id, game.game_id
            )
            box_score = self._game_players.box_score(team_id, game.game_id)
            game_result_technique = chance.technique
            player_technique = players.technique
            won = game.team_score > game.opponent_score
            games.append(
                GamePredictionError(
                    game_id=game.game_id,
                    date=game.date,
                    opponent_id=game.opponent_id,
                    home=game.home,
                    win_chance=chance.win_probability,
                    won=won,
                    correct=is_correct(chance.win_probability, won=won),
                    log_loss=log_loss(chance.win_probability, won=won),
                    brier=brier(chance.win_probability, won=won),
                    stats=stat_errors(players, box_score),
                    availability=availability_counts(players, box_score),
                ),
            )
        return PredictionErrors(team_id, game_result_technique, player_technique, games)
