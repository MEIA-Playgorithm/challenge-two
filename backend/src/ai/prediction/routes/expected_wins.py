"""The route of the expected wins of a team."""

from fastapi import APIRouter

from ai.prediction.prediction import ExpectedWins
from dependencies import ExpectedWinsServiceDep

router = APIRouter(tags=["Prediction"])


@router.get("/season/{team_id}/games/{game_id}/expected-wins")
def get_expected_wins(
    team_id: str, game_id: str, service: ExpectedWinsServiceDep, target: int | None = None
) -> ExpectedWins:
    return service.expected_wins(team_id, game_id, target)
