"""The route that trains a model."""

from fastapi import APIRouter
from pydantic import BaseModel, FiniteFloat

import linear_model
from linear_model import Algorithm, LinearModel

router = APIRouter(tags=["Training"])


class TrainRequest(BaseModel):
    algorithm: Algorithm
    features: list[str]
    targets: list[str]
    inputs: list[list[FiniteFloat | None]]
    outputs: list[list[FiniteFloat]]


@router.post("/train")
def post_train(request: TrainRequest) -> LinearModel:
    return linear_model.train(request.algorithm, request.features, request.targets, request.inputs, request.outputs)
