"""The route of the Markov decision process."""

from fastapi import APIRouter
from pydantic import BaseModel

import mdp
from mdp import Action, MdpResult

router = APIRouter(tags=["Markov decision process"])


class MdpRequest(BaseModel):
    start: str
    states: dict[str, dict[str, Action]]


@router.post("/mdp")
def post_mdp(request: MdpRequest) -> MdpResult:
    return mdp.solve(request.start, request.states)
