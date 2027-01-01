"""The route of the goals of the coach: the plans of a game in the order that his goals give."""

from fastapi import APIRouter

from ai.decision.goals import GoalsRequest, GoalsResult
from dependencies import GoalsServiceDep

router = APIRouter(tags=["Decision"])


@router.post("/season/{team_id}/games/{game_id}/goals")
def rank_goals(team_id: str, game_id: str, body: GoalsRequest, service: GoalsServiceDep) -> GoalsResult:
    return service.goals(team_id, game_id, body)
