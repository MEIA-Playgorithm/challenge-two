"""The route of a trade with the opponent."""

from fastapi import APIRouter
from pydantic import BaseModel

from ai.decision.priorities import ProfileName, Weights
from ai.decision.trade import TradeResult
from dependencies import TradeServiceDep

router = APIRouter(tags=["Decision"])


class TradeRequest(BaseModel):
    send: list[str] = []
    receive: list[str] = []
    profile: ProfileName | Weights = "balanced"


@router.post("/season/{team_id}/games/{game_id}/trade")
def evaluate_trade(team_id: str, game_id: str, body: TradeRequest, service: TradeServiceDep) -> TradeResult:
    return service.trade(team_id, game_id, body.send, body.receive, body.profile)
