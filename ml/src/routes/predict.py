"""The route that predicts with a model."""

from dataclasses import dataclass

from fastapi import APIRouter
from pydantic import BaseModel, FiniteFloat

import linear_model
from linear_model import LinearModel

router = APIRouter(tags=["Prediction"])


class PredictRequest(BaseModel):
    model: LinearModel
    inputs: list[list[FiniteFloat | None]]


@dataclass(frozen=True)
class Predictions:
    predictions: list[list[float]]


@router.post("/predict")
def post_predict(request: PredictRequest) -> Predictions:
    return Predictions(linear_model.predict(request.model, request.inputs))
