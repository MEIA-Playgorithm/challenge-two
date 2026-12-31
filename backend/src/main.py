"""The backend app: wiring, the error handlers and the server start. The routes sit in each folder."""

import argparse
from collections.abc import Callable
from typing import TYPE_CHECKING

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ai.decision.absences import AbsenceService
from ai.decision.closing_service import ClosingService
from ai.decision.game_read_service import GameReadService
from ai.decision.goals_service import GoalsService
from ai.decision.next_games_service import NextGamesService
from ai.decision.plan_checks_service import PlanChecksService
from ai.decision.plan_score_service import PlanScoreService
from ai.decision.plan_service import PlanService
from ai.decision.request_cache import RequestCache
from ai.decision.rest_service import RestService
from ai.decision.routes import closing, game_read, goals, next_games, plan, priorities, substitutions, trade
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.decision.trade_service import TradeService
from ai.decisions_client import DecisionsClient
from ai.evaluation.evaluation_service import EvaluationService
from ai.evaluation.routes import evaluation
from ai.ml_client import MlClient
from ai.prediction.box_score_service import BoxScoreService
from ai.prediction.expected_wins_service import ExpectedWinsService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.horizon_chance_service import HorizonChanceService
from ai.prediction.learned_roles import LearnedRoles
from ai.prediction.lineup_ranking_service import LineupRankingService
from ai.prediction.lineup_service import LineupService
from ai.prediction.player_predictor import PlayerPredictor
from ai.prediction.player_reader import PlayerReader
from ai.prediction.prediction_error_service import PredictionErrorService
from ai.prediction.roles_service import RolesService
from ai.prediction.routes import expected_wins, lineups, players, prediction_errors, roles, win_chance
from ai.prediction.win_chance_service import WinChanceService
from ai.training.model_repository import ModelRepository
from ai.training.routes import training
from ai.training.training_service import TrainingService
from config import (
    load_data_view_settings,
    load_decision_settings,
    load_expected_wins_settings,
    load_game_data_schema,
    load_minutes_settings,
    load_next_games_settings,
    load_rotation_settings,
    load_split_seasons,
    load_substitution_settings,
    load_training_specs,
)
from data.health import HealthService
from data.injury_audit_service import InjuryAuditService
from data.routes import health, season, tables
from data.season_service import SeasonService
from data.table_service import TableService
from errors import (
    EvaluationNotFoundError,
    GameNotFoundError,
    InvalidDataError,
    ModelNotFoundError,
    PlayerNotFoundError,
    ServiceDownError,
    TeamNotFoundError,
    UnknownTableError,
)
from preparation.preparation_service import PreparationService
from preparation.raw_data_repository import RawDataRepository
from preparation.raw_data_service import RawDataService
from preparation.routes import preparation
from settings import Settings, load_settings

if TYPE_CHECKING:
    from ai.decision.absences import AbsencePlans
    from ai.decision.plan_score_service import PlanChange
    from ai.decision.planning import PlanScore
    from ai.decision.trade import TradeSearch
    from ai.decision.trade_service import TradeTeams
    from ai.prediction.prediction import ExpectedWins, GamePlayers, PredictionErrors


def error_handler(status_code: int) -> Callable[[Request, Exception], JSONResponse]:
    """Make the handler that answers an error with a status code and the error message."""

    def handle(_request: Request, error: Exception) -> JSONResponse:
        return JSONResponse(status_code=status_code, content={"detail": str(error)})

    return handle


def add_services(app: FastAPI, settings: Settings, ml_client: MlClient, decisions_client: DecisionsClient) -> None:
    """Build the services and keep each one on the app state. The routes read them there."""
    raw_data_repository = RawDataRepository(settings.data_dir)
    game_data_schema = load_game_data_schema(settings.config_file)
    rotation_settings = load_rotation_settings(settings.config_file)

    raw_data_service = app.state.raw_data_service = RawDataService(game_data_schema, raw_data_repository)
    data_view_settings = load_data_view_settings(settings.config_file)
    database = settings.database
    model_repository = ModelRepository(database)
    expected_wins_cache: RequestCache[ExpectedWins] = RequestCache()
    prediction_errors_cache: RequestCache[PredictionErrors] = RequestCache()
    # "Search every team" asks for 29 teams, so the second cache holds the searches of several game days.
    trade_caches: tuple[RequestCache[TradeTeams], RequestCache[TradeSearch]] = (RequestCache(), RequestCache(256))
    absence_cache: RequestCache[AbsencePlans] = RequestCache()
    goals_cache: RequestCache[list[tuple[str, PlanScore]]] = RequestCache()
    # A plan of the next games holds up to 33 problems, and the coach changes the players who rest.
    rest_caches: tuple[RequestCache[PlanChange | None], RequestCache[tuple[float, ...]]] = (
        RequestCache(256),
        RequestCache(),
    )
    # The players and their starting coefficients of several games: every page of a game day reads them.
    player_caches: tuple[RequestCache[GamePlayers], RequestCache[dict[str, float]]] = (
        RequestCache(256),
        RequestCache(256),
    )
    app.state.preparation_service = PreparationService(
        game_data_schema,
        raw_data_repository,
        database,
        rotation_settings.weights,
        ml_client,
        caches=(
            expected_wins_cache,
            prediction_errors_cache,
            *trade_caches,
            absence_cache,
            goals_cache,
            *rest_caches,
            *player_caches,
        ),
    )
    app.state.table_service = TableService(game_data_schema, raw_data_repository, raw_data_service, database)
    app.state.injury_audit_service = InjuryAuditService(database)
    season_service = SeasonService(game_data_schema, data_view_settings, database, raw_data_service)
    win_chance_service = WinChanceService(game_data_schema, data_view_settings, database, ml_client, model_repository)
    player_reader = PlayerReader(game_data_schema, data_view_settings, database, raw_data_service)
    game_players_service = GamePlayersService(
        player_reader,
        PlayerPredictor(game_data_schema, ml_client),
        model_repository,
        rotation_settings.weights,
        player_caches[0],
        LearnedRoles(ml_client, model_repository),
    )
    box_score_service = BoxScoreService(player_reader)
    app.state.roles_service = RolesService(game_players_service, model_repository)
    app.state.prediction_error_service = PredictionErrorService(
        season_service,
        win_chance_service,
        game_players_service,
        box_score_service,
        model_repository,
        prediction_errors_cache,
    )
    minutes_settings = load_minutes_settings(settings.config_file)
    lineup_service = LineupService(model_repository, database, player_caches[1])
    plan_service = PlanService(
        rotation_settings,
        load_decision_settings(settings.config_file),
        minutes_settings,
        game_players_service,
        decisions_client,
        lineup_service,
    )
    plan_score_service = PlanScoreService(plan_service, game_players_service, win_chance_service, model_repository)
    app.state.plan_checks_service = PlanChecksService(plan_service, game_players_service)
    app.state.absence_service = AbsenceService(
        plan_service, game_players_service, win_chance_service, model_repository, absence_cache
    )
    app.state.game_read_service = GameReadService(
        plan_score_service, game_players_service, win_chance_service, model_repository, minutes_settings
    )
    horizon_chance_service = HorizonChanceService(
        game_data_schema, data_view_settings, database, ml_client, model_repository, rotation_settings.weights
    )
    app.state.trade_service = TradeService(
        plan_service, game_players_service, horizon_chance_service, model_repository, *trade_caches
    )
    app.state.expected_wins_service = ExpectedWinsService(
        load_expected_wins_settings(settings.config_file),
        data_view_settings,
        season_service,
        horizon_chance_service,
        model_repository,
        expected_wins_cache,
    )
    app.state.next_games_service = NextGamesService(
        load_next_games_settings(settings.config_file),
        minutes_settings,
        data_view_settings,
        season_service,
        horizon_chance_service,
        game_players_service,
        plan_service,
        model_repository,
        decisions_client,
    )
    app.state.rest_service = RestService(
        data_view_settings,
        season_service,
        horizon_chance_service,
        game_players_service,
        plan_service,
        lineup_service,
        model_repository,
        *rest_caches,
    )
    app.state.substitution_mdp_service = SubstitutionMdpService(
        rotation_settings,
        load_substitution_settings(settings.config_file),
        plan_service,
        game_players_service,
        decisions_client,
    )
    app.state.goals_service = GoalsService(
        plan_score_service, game_players_service, win_chance_service, model_repository, goals_cache
    )
    app.state.closing_service = ClosingService(
        settings.evaluation_file.parent, season_service, win_chance_service, decisions_client
    )

    app.state.season_service = season_service
    app.state.win_chance_service = win_chance_service
    app.state.game_players_service = game_players_service
    app.state.plan_service = plan_service
    app.state.plan_score_service = plan_score_service
    app.state.box_score_service = box_score_service
    app.state.model_repository = model_repository
    app.state.lineup_service = lineup_service
    app.state.horizon_chance_service = horizon_chance_service
    app.state.lineup_ranking_service = LineupRankingService(model_repository, player_reader)


def add_model_services(
    app: FastAPI,
    settings: Settings,
    ml_client: MlClient,
    decisions_client: DecisionsClient,
    model_repository: ModelRepository,
    raw_data_service: RawDataService,
) -> None:
    """Build the services that train, check and score the models."""
    training_specs = load_training_specs(settings.config_file)
    app.state.health_service = HealthService(
        settings.version,
        ml_client,
        decisions_client,
        settings.database,
        model_repository,
        [spec.name for spec in training_specs],
    )
    app.state.training_service = TrainingService(
        ml_client,
        model_repository,
        training_specs,
        load_game_data_schema(settings.config_file),
        load_split_seasons(settings.config_file),
        settings.database,
        load_rotation_settings(settings.config_file).weights,
        raw_data_service,
    )
    app.state.evaluation_service = EvaluationService(settings.evaluation_file)


def create_app(settings: Settings, ml_client: MlClient, decisions_client: DecisionsClient) -> FastAPI:
    app = FastAPI(title=settings.app_name, version=settings.version)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Each error class has one status code. A service raises it and the handler answers.
    statuses = {
        UnknownTableError: 404,
        TeamNotFoundError: 404,
        GameNotFoundError: 404,
        PlayerNotFoundError: 404,
        ModelNotFoundError: 404,
        EvaluationNotFoundError: 404,
        InvalidDataError: 422,
        ServiceDownError: 503,
    }
    for error_class, status_code in statuses.items():
        app.add_exception_handler(error_class, error_handler(status_code))

    add_services(app, settings, ml_client, decisions_client)
    add_model_services(
        app, settings, ml_client, decisions_client, app.state.model_repository, app.state.raw_data_service
    )
    app.include_router(health.router)
    app.include_router(preparation.router)
    app.include_router(season.router)
    app.include_router(tables.router)
    app.include_router(win_chance.router)
    app.include_router(players.router)
    app.include_router(roles.router)
    app.include_router(prediction_errors.router)
    app.include_router(expected_wins.router)
    app.include_router(plan.router)
    app.include_router(substitutions.router)
    app.include_router(game_read.router)
    app.include_router(closing.router)
    app.include_router(goals.router)
    app.include_router(next_games.router)
    app.include_router(trade.router)
    app.include_router(priorities.router)
    app.include_router(training.router)
    app.include_router(evaluation.router)
    app.include_router(lineups.router)
    return app


load_dotenv()
settings = load_settings()
app = create_app(settings, MlClient(settings.ml_url), DecisionsClient(settings.decisions_url))


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the backend server.")
    parser.add_argument("--dev", action="store_true", help="Reload when the code changes.")
    args = parser.parse_args()

    if args.dev:
        # Uvicorn reloads only an app it can import again by name.
        uvicorn.run("main:app", host=settings.host, port=settings.port, reload=True)
    else:
        uvicorn.run(app, host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
