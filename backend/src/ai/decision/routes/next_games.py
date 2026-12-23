"""The route of the plan of the next games."""

from fastapi import APIRouter

from ai.decision.next_games import HorizonPlan, HorizonRequest
from dependencies import NextGamesServiceDep

router = APIRouter(tags=["Decision"])


@router.post("/season/{team_id}/games/{game_id}/horizon")
def plan_next_games(team_id: str, game_id: str, body: HorizonRequest, service: NextGamesServiceDep) -> HorizonPlan:
    return service.horizon(team_id, game_id, body)
