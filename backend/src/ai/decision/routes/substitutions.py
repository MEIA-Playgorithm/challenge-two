"""The route of the substitution order."""

from fastapi import APIRouter

from ai.decision.planning import SubstitutionsResult
from ai.decision.routes.minutes import MinutesRequest
from dependencies import SubstitutionMdpServiceDep

router = APIRouter(tags=["Decision"])


@router.post("/season/{team_id}/games/{game_id}/substitutions")
def plan_substitutions(
    team_id: str, game_id: str, body: MinutesRequest, service: SubstitutionMdpServiceDep
) -> SubstitutionsResult:
    return service.substitutions(team_id, game_id, body.comparisons, dict(body.locks))
