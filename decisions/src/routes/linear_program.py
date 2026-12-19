"""The route of the 0/1 linear program."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

import linear_programming
from linear_programming import LinearProgramResult

router = APIRouter(tags=["Linear program"])


class Constraint(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    terms: dict[str, float]
    lower: float | None = None
    upper: float | None = None


class LinearProgramRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    variables: list[str]
    maximize: dict[str, float]
    constraints: list[Constraint]


@router.post("/linear-program")
def post_linear_program(request: LinearProgramRequest) -> LinearProgramResult:
    constraints = [(constraint.terms, constraint.lower, constraint.upper) for constraint in request.constraints]
    return linear_programming.linear_program(request.variables, request.maximize, constraints)
