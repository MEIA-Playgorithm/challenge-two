"""The route that prepares the data: clean the raw CSV files, build the features and write the tables."""

from fastapi import APIRouter

from dependencies import PreparationServiceDep
from preparation.preparation_service import PreparationResult

router = APIRouter(tags=["Preparation"])


@router.post("/preparation")
def prepare(service: PreparationServiceDep) -> PreparationResult:
    return service.prepare()
