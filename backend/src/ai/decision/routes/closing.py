"""The route of the last quarter: when the starters can rest."""

from fastapi import APIRouter

from ai.decision.closing import ClosingPlan, Risk
from dependencies import ClosingServiceDep

router = APIRouter(tags=["Decision"])


@router.get("/season/{team_id}/games/{game_id}/closing")
def plan_closing(team_id: str, game_id: str, service: ClosingServiceDep, risk: Risk = "careful") -> ClosingPlan:
    return service.closing(team_id, game_id, risk)
