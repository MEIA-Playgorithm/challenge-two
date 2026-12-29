"""The route that predicts with a model."""

from dataclasses import dataclass

from fastapi import APIRouter
from pydantic import BaseModel, FiniteFloat

import linear_model
import sparse_model
import tabular_model
from linear_model import LinearModel
from tabular_model import TabularModel

router = APIRouter(tags=["Prediction"])


class PredictRequest(BaseModel):
    model: LinearModel | TabularModel
    inputs: list[list[FiniteFloat | None]]


@dataclass(frozen=True)
class Predictions:
    predictions: list[list[float]]


@router.post("/predict")
def post_predict(request: PredictRequest) -> Predictions:
    if isinstance(request.model, TabularModel):
        return Predictions(tabular_model.predict(request.model, request.inputs))
    return Predictions(linear_model.predict(request.model, request.inputs))


class SparsePredictRequest(BaseModel):
    model: LinearModel
    inputs: list[dict[str, FiniteFloat]]


@router.post("/predict/sparse")
def post_sparse_predict(request: SparsePredictRequest) -> Predictions:
    return Predictions(sparse_model.predict(request.model, request.inputs))
