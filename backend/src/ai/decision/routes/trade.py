"""The routes of the trades: the players of a team, the value of a trade and the trades that both teams can accept."""

from fastapi import APIRouter
from pydantic import BaseModel

from ai.decision.trade import TradeResult, TradeSearch
from ai.prediction.prediction import GamePlayers
from dependencies import TradeServiceDep

router = APIRouter(tags=["Decision"])


class TradeRequest(BaseModel):
    partner_id: str
    send: list[str] = []
    receive: list[str] = []


class TradeSearchRequest(BaseModel):
    partner_id: str
    untouchable: list[str] = []
    wanted: list[str] = []


@router.get("/season/{team_id}/games/{game_id}/trade/players/{roster_team_id}")
def trade_players(team_id: str, game_id: str, roster_team_id: str, service: TradeServiceDep) -> GamePlayers:
    return service.players(team_id, game_id, roster_team_id)


@router.post("/season/{team_id}/games/{game_id}/trade")
def evaluate_trade(team_id: str, game_id: str, body: TradeRequest, service: TradeServiceDep) -> TradeResult:
    return service.trade(team_id, game_id, body.partner_id, body.send, body.receive)


@router.post("/season/{team_id}/games/{game_id}/trade/search")
def find_trades(team_id: str, game_id: str, body: TradeSearchRequest, service: TradeServiceDep) -> TradeSearch:
    return service.find(team_id, game_id, body.partner_id, body.untouchable, body.wanted)
