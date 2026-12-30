"""The route that trains a model."""

from fastapi import APIRouter
from pydantic import BaseModel, Field, FiniteFloat

import linear_model
import sparse_model
import tabular_model
from errors import BadRequestError
from linear_model import Algorithm, LinearModel
from tabular_model import Algorithm as TabularAlgorithm
from tabular_model import TabularModel, Task

router = APIRouter(tags=["Training"])


class TrainRequest(BaseModel):
    algorithm: Algorithm | TabularAlgorithm
    task: Task | None = None
    parameters: dict[str, FiniteFloat] = Field(default_factory=dict)
    features: list[str]
    targets: list[str]
    inputs: list[list[FiniteFloat | None]]
    outputs: list[list[FiniteFloat]]


@router.post("/train")
def post_train(request: TrainRequest) -> LinearModel | TabularModel:
    if request.algorithm in ("logistic_regression", "random_forest", "gradient_boosting"):
        return tabular_model.train(
            request.algorithm,
            request.task or "classification",
            request.features,
            request.targets,
            request.inputs,
            request.outputs,
            request.parameters,
        )
    if request.algorithm == "ridge" and request.parameters:
        if set(request.parameters) != {"alpha"} or request.parameters["alpha"] not in (1, 100):
            raise BadRequestError("ridge alpha must be 1 or 100")
        if request.task == "classification":
            raise BadRequestError("ridge requires regression")
        return linear_model.train(
            request.algorithm,
            request.features,
            request.targets,
            request.inputs,
            request.outputs,
            alpha=request.parameters["alpha"],
        )
    if request.parameters or request.task == "classification":
        raise BadRequestError("linear and ridge requests support regression with their fixed settings")
    return linear_model.train(request.algorithm, request.features, request.targets, request.inputs, request.outputs)


class SparseTrainRequest(BaseModel):
    inputs: list[dict[str, FiniteFloat]]
    outputs: list[FiniteFloat]
    alpha: FiniteFloat


@router.post("/train/sparse-ridge")
def post_sparse_train(request: SparseTrainRequest) -> LinearModel:
    return sparse_model.train(request.inputs, request.outputs, request.alpha)
