"""The service providers of the routes. Each one reads a service that create_app keeps on the app state."""

from typing import Annotated

from fastapi import Depends, Request

from ai.decision.plan_service import PlanService
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.prediction.expected_wins_service import ExpectedWinsService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction_error_service import PredictionErrorService
from ai.prediction.win_chance_service import WinChanceService
from ai.training.model_repository import ModelRepository
from ai.training.training_service import TrainingService
from data.health import HealthService
from data.injury_audit_service import InjuryAuditService
from data.season_service import SeasonService
from data.table_service import TableService
from preparation.preparation_service import PreparationService


def get_health_service(request: Request) -> HealthService:
    return request.app.state.health_service


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]


def get_preparation_service(request: Request) -> PreparationService:
    return request.app.state.preparation_service


PreparationServiceDep = Annotated[PreparationService, Depends(get_preparation_service)]


def get_table_service(request: Request) -> TableService:
    return request.app.state.table_service


TableServiceDep = Annotated[TableService, Depends(get_table_service)]


def get_injury_audit_service(request: Request) -> InjuryAuditService:
    return request.app.state.injury_audit_service


InjuryAuditServiceDep = Annotated[InjuryAuditService, Depends(get_injury_audit_service)]


def get_season_service(request: Request) -> SeasonService:
    return request.app.state.season_service


SeasonServiceDep = Annotated[SeasonService, Depends(get_season_service)]


def get_win_chance_service(request: Request) -> WinChanceService:
    return request.app.state.win_chance_service


WinChanceServiceDep = Annotated[WinChanceService, Depends(get_win_chance_service)]


def get_game_players_service(request: Request) -> GamePlayersService:
    return request.app.state.game_players_service


GamePlayersServiceDep = Annotated[GamePlayersService, Depends(get_game_players_service)]


def get_prediction_error_service(request: Request) -> PredictionErrorService:
    return request.app.state.prediction_error_service


PredictionErrorServiceDep = Annotated[PredictionErrorService, Depends(get_prediction_error_service)]


def get_expected_wins_service(request: Request) -> ExpectedWinsService:
    return request.app.state.expected_wins_service


ExpectedWinsServiceDep = Annotated[ExpectedWinsService, Depends(get_expected_wins_service)]


def get_plan_service(request: Request) -> PlanService:
    return request.app.state.plan_service


PlanServiceDep = Annotated[PlanService, Depends(get_plan_service)]


def get_substitution_mdp_service(request: Request) -> SubstitutionMdpService:
    return request.app.state.substitution_mdp_service


SubstitutionMdpServiceDep = Annotated[SubstitutionMdpService, Depends(get_substitution_mdp_service)]


def get_model_repository(request: Request) -> ModelRepository:
    return request.app.state.model_repository


ModelRepositoryDep = Annotated[ModelRepository, Depends(get_model_repository)]


def get_training_service(request: Request) -> TrainingService:
    return request.app.state.training_service


TrainingServiceDep = Annotated[TrainingService, Depends(get_training_service)]
