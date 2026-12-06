"""The service providers of the routes. Each one reads a service that create_app keeps on the app state."""

from typing import Annotated

from fastapi import Depends, Request

from ai.decision.evaluation_service import EvaluationService
from ai.decision.minutes_service import MinutesService
from ai.decision.ranking_service import RankingService
from ai.decision.rest_service import RestService
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.prediction.expected_wins_service import ExpectedWinsService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.prediction_error_service import PredictionErrorService
from ai.prediction.win_chance_service import WinChanceService
from ai.training.training_service import TrainingService
from data.health import HealthService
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


def get_ranking_service(request: Request) -> RankingService:
    return request.app.state.ranking_service


RankingServiceDep = Annotated[RankingService, Depends(get_ranking_service)]


def get_minutes_service(request: Request) -> MinutesService:
    return request.app.state.minutes_service


MinutesServiceDep = Annotated[MinutesService, Depends(get_minutes_service)]


def get_rest_service(request: Request) -> RestService:
    return request.app.state.rest_service


RestServiceDep = Annotated[RestService, Depends(get_rest_service)]


def get_substitution_mdp_service(request: Request) -> SubstitutionMdpService:
    return request.app.state.substitution_mdp_service


SubstitutionMdpServiceDep = Annotated[SubstitutionMdpService, Depends(get_substitution_mdp_service)]


def get_evaluation_service(request: Request) -> EvaluationService:
    return request.app.state.evaluation_service


EvaluationServiceDep = Annotated[EvaluationService, Depends(get_evaluation_service)]


def get_training_service(request: Request) -> TrainingService:
    return request.app.state.training_service


TrainingServiceDep = Annotated[TrainingService, Depends(get_training_service)]
