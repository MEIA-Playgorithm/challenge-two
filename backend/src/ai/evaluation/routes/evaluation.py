"""The route of the evaluation of the decisions."""

from fastapi import APIRouter

from ai.evaluation.evaluation import CloseGames, Evaluation
from dependencies import EvaluationServiceDep

router = APIRouter(tags=["Evaluation"])


@router.get("/evaluation")
def get_evaluation(service: EvaluationServiceDep) -> Evaluation:
    return service.read()


@router.get("/evaluation/close-games")
def get_close_games(service: EvaluationServiceDep) -> CloseGames:
    return service.read_close_games()
