"""The routes of the players of a game: the predictions and the real box score."""

from typing import Annotated

from fastapi import APIRouter, Query

from ai.prediction.prediction import GameBoxScore, GamePlayers
from dependencies import BoxScoreServiceDep, GamePlayersServiceDep

router = APIRouter(tags=["Prediction"])


@router.get("/season/{team_id}/games/{game_id}/players")
def get_game_players(
    team_id: str, game_id: str, service: GamePlayersServiceDep, joining: Annotated[tuple[str, ...], Query()] = ()
) -> GamePlayers:
    return service.players(team_id, game_id, joining)


@router.get("/season/{team_id}/games/{game_id}/box-score")
def get_game_box_score(team_id: str, game_id: str, service: BoxScoreServiceDep) -> GameBoxScore:
    return service.box_score(team_id, game_id)
