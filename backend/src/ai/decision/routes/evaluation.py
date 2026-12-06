"""The route of the evaluation of 3 plans."""

from fastapi import APIRouter

from ai.decision.planning import EvaluationResult
from ai.decision.routes.minutes import MinutesRequest
from dependencies import EvaluationServiceDep

router = APIRouter(tags=["Decision"])


@router.post("/season/{team_id}/games/{game_id}/evaluation")
def evaluate_plans(team_id: str, game_id: str, body: MinutesRequest, service: EvaluationServiceDep) -> EvaluationResult:
    return service.evaluation(team_id, game_id, body.comparisons, dict(body.locks))
