"""The route of the rest plan over the next games."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from ai.decision.planning import RestResult
from dependencies import RestServiceDep

router = APIRouter(tags=["Decision"])


class RestRequest(BaseModel):
    comparisons: list[list[float]] | None = None
    locks: dict[str, Literal["out", "starter"]]


@router.post("/season/{team_id}/games/{game_id}/rest")
def plan_rest(team_id: str, game_id: str, body: RestRequest, service: RestServiceDep) -> RestResult:
    return service.rest(team_id, game_id, body.comparisons, dict(body.locks))
