"""The route of the substitution order."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from ai.decision.planning import SubstitutionsResult
from dependencies import SubstitutionMdpServiceDep

router = APIRouter(tags=["Decision"])


class SubstitutionsRequest(BaseModel):
    comparisons: list[list[float]] | None = None
    locks: dict[str, Literal["out", "starter"]]


@router.post("/season/{team_id}/games/{game_id}/substitutions")
def plan_substitutions(
    team_id: str, game_id: str, body: SubstitutionsRequest, service: SubstitutionMdpServiceDep
) -> SubstitutionsResult:
    return service.substitutions(team_id, game_id, body.comparisons, dict(body.locks))
