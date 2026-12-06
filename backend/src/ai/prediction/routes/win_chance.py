"""The route of the win chance of a game."""

from fastapi import APIRouter

from ai.prediction.prediction import WinChance
from dependencies import WinChanceServiceDep

router = APIRouter(tags=["Prediction"])


@router.get("/season/{team_id}/win-chance/{game_id}")
def get_win_chance(team_id: str, game_id: str, service: WinChanceServiceDep) -> WinChance:
    return service.win_chance(team_id, game_id)
