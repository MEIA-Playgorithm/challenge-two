"""The route of the starting-five coefficients with the names of the players."""

from fastapi import APIRouter

from ai.prediction.lineup_ranking_service import LineupRanking
from dependencies import LineupRankingServiceDep

router = APIRouter(tags=["Prediction"])


@router.get("/lineup-coefficients")
def get_lineup_coefficients(service: LineupRankingServiceDep) -> LineupRanking:
    return service.ranking()
