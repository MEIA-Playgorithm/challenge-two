"""The route of TOPSIS."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

import decisions
from decisions import TopsisResult

router = APIRouter(tags=["TOPSIS"])


class TopsisRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    matrix: list[list[float]]
    weights: list[float]
    benefit: list[bool]


@router.post("/topsis")
def post_topsis(request: TopsisRequest) -> TopsisResult:
    return decisions.topsis(request.matrix, request.weights, request.benefit)
