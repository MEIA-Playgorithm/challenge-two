"""The route of the game read."""

from fastapi import APIRouter

from ai.decision.game_read import GameRead
from dependencies import GameReadServiceDep

router = APIRouter(tags=["Decision"])


@router.get("/season/{team_id}/games/{game_id}/game-read")
def get_game_read(team_id: str, game_id: str, service: GameReadServiceDep) -> GameRead:
    return service.game_read(team_id, game_id)
