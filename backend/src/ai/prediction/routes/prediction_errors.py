"""The route of the prediction errors of a team."""

from fastapi import APIRouter

from ai.prediction.prediction import PredictionErrors
from dependencies import PredictionErrorServiceDep

router = APIRouter(tags=["Prediction"])


@router.get("/season/{team_id}/prediction-errors")
def get_prediction_errors(team_id: str, service: PredictionErrorServiceDep) -> PredictionErrors:
    return service.prediction_errors(team_id)
