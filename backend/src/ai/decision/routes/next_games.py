"""The routes of the next games: the effort of each one and the rest nights of the key players."""

from fastapi import APIRouter

from ai.decision.next_games import HorizonPlan, HorizonRequest
from ai.decision.rest_nights import RestPlan, RestRequest
from dependencies import NextGamesServiceDep, RestServiceDep

router = APIRouter(tags=["Decision"])


@router.post("/season/{team_id}/games/{game_id}/horizon")
def plan_next_games(team_id: str, game_id: str, body: HorizonRequest, service: NextGamesServiceDep) -> HorizonPlan:
    return service.horizon(team_id, game_id, body)


@router.post("/season/{team_id}/games/{game_id}/rest")
def plan_rest_nights(team_id: str, game_id: str, body: RestRequest, service: RestServiceDep) -> RestPlan:
    return service.rest(team_id, game_id, body)
