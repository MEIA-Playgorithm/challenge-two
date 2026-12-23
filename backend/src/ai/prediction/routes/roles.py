"""The route of the player roles of a game."""

from fastapi import APIRouter

from ai.prediction.prediction import PlayerRoles
from dependencies import RolesServiceDep

router = APIRouter(tags=["Prediction"])


@router.get("/season/{team_id}/games/{game_id}/roles")
def get_player_roles(team_id: str, game_id: str, service: RolesServiceDep) -> PlayerRoles:
    return service.roles(team_id, game_id)
