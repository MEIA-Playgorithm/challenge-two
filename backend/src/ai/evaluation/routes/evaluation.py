"""The route of the evaluation of the decisions."""

from fastapi import APIRouter

from ai.evaluation.evaluation import Evaluation
from dependencies import EvaluationServiceDep

router = APIRouter(tags=["Evaluation"])


@router.get("/evaluation")
def get_evaluation(service: EvaluationServiceDep) -> Evaluation:
    return service.read()
