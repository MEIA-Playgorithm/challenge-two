"""The service providers of the routes. Each one reads a service that create_app keeps on the app state."""

from typing import Annotated

from fastapi import Depends, Request

from ai.decision.absences import AbsenceService
from ai.decision.closing_service import ClosingService
from ai.decision.game_read_service import GameReadService
from ai.decision.goals_service import GoalsService
from ai.decision.next_games_service import NextGamesService
from ai.decision.plan_checks_service import PlanChecksService
from ai.decision.plan_score_service import PlanScoreService
from ai.decision.plan_service import PlanService
from ai.decision.rest_service import RestService
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.decision.trade_service import TradeService
from ai.evaluation.evaluation_service import EvaluationService
from ai.prediction.box_score_service import BoxScoreService
from ai.prediction.expected_wins_service import ExpectedWinsService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.lineup_ranking_service import LineupRankingService
from ai.prediction.lineup_service import LineupService
from ai.prediction.prediction_error_service import PredictionErrorService
from ai.prediction.roles_service import RolesService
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


def get_evaluation_service(request: Request) -> EvaluationService:
    return request.app.state.evaluation_service


EvaluationServiceDep = Annotated[EvaluationService, Depends(get_evaluation_service)]


def get_plan_score_service(request: Request) -> PlanScoreService:
    return request.app.state.plan_score_service


PlanScoreServiceDep = Annotated[PlanScoreService, Depends(get_plan_score_service)]


def get_plan_checks_service(request: Request) -> PlanChecksService:
    return request.app.state.plan_checks_service


PlanChecksServiceDep = Annotated[PlanChecksService, Depends(get_plan_checks_service)]


def get_game_read_service(request: Request) -> GameReadService:
    return request.app.state.game_read_service


GameReadServiceDep = Annotated[GameReadService, Depends(get_game_read_service)]


def get_box_score_service(request: Request) -> BoxScoreService:
    return request.app.state.box_score_service


BoxScoreServiceDep = Annotated[BoxScoreService, Depends(get_box_score_service)]


def get_next_games_service(request: Request) -> NextGamesService:
    return request.app.state.next_games_service


NextGamesServiceDep = Annotated[NextGamesService, Depends(get_next_games_service)]


def get_rest_service(request: Request) -> RestService:
    return request.app.state.rest_service


RestServiceDep = Annotated[RestService, Depends(get_rest_service)]


def get_absence_service(request: Request) -> AbsenceService:
    return request.app.state.absence_service


AbsenceServiceDep = Annotated[AbsenceService, Depends(get_absence_service)]


def get_roles_service(request: Request) -> RolesService:
    return request.app.state.roles_service


RolesServiceDep = Annotated[RolesService, Depends(get_roles_service)]


def get_trade_service(request: Request) -> TradeService:
    return request.app.state.trade_service


TradeServiceDep = Annotated[TradeService, Depends(get_trade_service)]


def get_lineup_service(request: Request) -> LineupService:
    return request.app.state.lineup_service


LineupServiceDep = Annotated[LineupService, Depends(get_lineup_service)]


def get_lineup_ranking_service(request: Request) -> LineupRankingService:
    return request.app.state.lineup_ranking_service


LineupRankingServiceDep = Annotated[LineupRankingService, Depends(get_lineup_ranking_service)]


def get_closing_service(request: Request) -> ClosingService:
    return request.app.state.closing_service


ClosingServiceDep = Annotated[ClosingService, Depends(get_closing_service)]


def get_goals_service(request: Request) -> GoalsService:
    return request.app.state.goals_service


GoalsServiceDep = Annotated[GoalsService, Depends(get_goals_service)]
