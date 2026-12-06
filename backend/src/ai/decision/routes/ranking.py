"""The route of the player ranking."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from ai.decision.planning import Ranking
from dependencies import RankingServiceDep

router = APIRouter(tags=["Decision"])


class RankingRequest(BaseModel):
    comparisons: list[list[float]]
    locks: dict[str, Literal["out", "starter"]]


@router.post("/season/{team_id}/games/{game_id}/ranking")
def rank_players(team_id: str, game_id: str, body: RankingRequest, service: RankingServiceDep) -> Ranking:
    return service.ranking(team_id, game_id, body.comparisons, dict(body.locks))
