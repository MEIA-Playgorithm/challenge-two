"""The route of the minutes plan."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from ai.decision.planning import MinutesResult
from dependencies import MinutesServiceDep

router = APIRouter(tags=["Decision"])


class MinutesRequest(BaseModel):
    comparisons: list[list[float]]
    locks: dict[str, Literal["out", "starter"]]


@router.post("/season/{team_id}/games/{game_id}/minutes")
def plan_minutes(team_id: str, game_id: str, body: MinutesRequest, service: MinutesServiceDep) -> MinutesResult:
    return service.minutes(team_id, game_id, body.comparisons, dict(body.locks))
