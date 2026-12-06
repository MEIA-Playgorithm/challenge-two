"""The route of the analytic hierarchy process."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

import decisions
from decisions import AhpResult

router = APIRouter(tags=["AHP"])


class AhpRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    comparisons: list[list[float]]


@router.post("/ahp")
def post_ahp(request: AhpRequest) -> AhpResult:
    return decisions.ahp(request.comparisons)
