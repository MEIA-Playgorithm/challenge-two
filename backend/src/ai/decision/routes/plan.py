"""The routes of the plan of a game: the minutes, the win chance, the checks and the plans without 1 player."""

from fastapi import APIRouter

from ai.decision.absences import AbsencePlans
from ai.decision.planning import PlanChecks, PlanRequest, PlanResult, PlanScore
from dependencies import AbsenceServiceDep, PlanChecksServiceDep, PlanScoreServiceDep, PlanServiceDep

router = APIRouter(tags=["Decision"])


@router.post("/season/{team_id}/games/{game_id}/plan")
def plan_game(team_id: str, game_id: str, body: PlanRequest, service: PlanServiceDep) -> PlanResult:
    return service.plan(team_id, game_id, body)


@router.post("/season/{team_id}/games/{game_id}/plan/win-chance")
def score_plan(team_id: str, game_id: str, body: PlanRequest, service: PlanScoreServiceDep) -> PlanScore:
    return service.score(team_id, game_id, body)


@router.post("/season/{team_id}/games/{game_id}/plan/checks")
def check_plan(team_id: str, game_id: str, body: PlanRequest, service: PlanChecksServiceDep) -> PlanChecks:
    return service.checks(team_id, game_id, body)


@router.post("/season/{team_id}/games/{game_id}/plan/absences")
def plan_absences(team_id: str, game_id: str, body: PlanRequest, service: AbsenceServiceDep) -> AbsencePlans:
    return service.absences(team_id, game_id, body)
