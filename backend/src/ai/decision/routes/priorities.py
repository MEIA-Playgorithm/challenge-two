"""The routes of the coach priorities."""

from fastapi import APIRouter
from pydantic import BaseModel

from ai.decision.priorities import Pair, Priorities, ahp, profiles

router = APIRouter(tags=["Decision"])


class AhpRequest(BaseModel):
    pairs: list[Pair]


@router.get("/priorities/profiles")
def get_profiles() -> list[Priorities]:
    return profiles()


@router.post("/priorities/ahp")
def weigh_priorities(body: AhpRequest) -> Priorities:
    return ahp(body.pairs)
