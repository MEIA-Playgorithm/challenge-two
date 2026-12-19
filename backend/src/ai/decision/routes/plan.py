"""The route of the starting five and the minutes plan."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from ai.decision.planning import PlanResult
from dependencies import PlanServiceDep

router = APIRouter(tags=["Decision"])


class PlanRequest(BaseModel):
    comparisons: list[list[float]] | None = None
    locks: dict[str, Literal["out", "starter"]]


@router.post("/season/{team_id}/games/{game_id}/plan")
def plan_game(team_id: str, game_id: str, body: PlanRequest, service: PlanServiceDep) -> PlanResult:
    return service.plan(team_id, game_id, body.comparisons, dict(body.locks))
