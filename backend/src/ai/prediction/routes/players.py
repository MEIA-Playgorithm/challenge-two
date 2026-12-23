"""The routes of the players of a game: the predictions and the real box score."""

from fastapi import APIRouter

from ai.prediction.prediction import GameBoxScore, GamePlayers
from dependencies import BoxScoreServiceDep, GamePlayersServiceDep

router = APIRouter(tags=["Prediction"])


@router.get("/season/{team_id}/games/{game_id}/players")
def get_game_players(team_id: str, game_id: str, service: GamePlayersServiceDep) -> GamePlayers:
    return service.players(team_id, game_id)


@router.get("/season/{team_id}/games/{game_id}/box-score")
def get_game_box_score(team_id: str, game_id: str, service: BoxScoreServiceDep) -> GameBoxScore:
    return service.box_score(team_id, game_id)
