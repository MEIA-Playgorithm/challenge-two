"""The backend app: wiring, the error handlers and the server start. The routes sit in each folder."""

import argparse
from collections.abc import Callable

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ai.decision.game_read_service import GameReadService
from ai.decision.next_games_service import NextGamesService
from ai.decision.plan_checks_service import PlanChecksService
from ai.decision.plan_score_service import PlanScoreService
from ai.decision.plan_service import PlanService
from ai.decision.routes import game_read, next_games, plan, priorities, substitutions
from ai.decision.substitution_mdp_service import SubstitutionMdpService
from ai.decisions_client import DecisionsClient
from ai.ml_client import MlClient
from ai.prediction.box_score_service import BoxScoreService
from ai.prediction.expected_wins_service import ExpectedWinsService
from ai.prediction.game_players_service import GamePlayersService
from ai.prediction.horizon_chance_service import HorizonChanceService
from ai.prediction.player_predictor import PlayerPredictor
from ai.prediction.player_reader import PlayerReader
from ai.prediction.prediction_error_service import PredictionErrorService
from ai.prediction.routes import expected_wins, players, prediction_errors, win_chance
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
    GameNotFoundError,
    InvalidDataError,
    ModelNotFoundError,
    PlayerNotFoundError,
    TeamNotFoundError,
    UnknownTableError,
)
from preparation.preparation_service import PreparationService
from preparation.raw_data_repository import RawDataRepository
from preparation.raw_data_service import RawDataService
from preparation.routes import preparation
from settings import Settings, load_settings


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

    raw_data_service = RawDataService(game_data_schema, raw_data_repository)
    data_view_settings = load_data_view_settings(settings.config_file)
    database = settings.database
    model_repository = ModelRepository(database)
    training_specs = load_training_specs(settings.config_file)
    preparation_service = PreparationService(
        game_data_schema, data_view_settings, raw_data_repository, database, rotation_settings.weights
    )
    table_service = TableService(game_data_schema, raw_data_repository, raw_data_service, database)
    split_seasons = load_split_seasons(settings.config_file)
    injury_audit_service = InjuryAuditService(database)
    season_service = SeasonService(game_data_schema, data_view_settings, database, raw_data_service)
    win_chance_service = WinChanceService(game_data_schema, data_view_settings, database, ml_client, model_repository)
    player_reader = PlayerReader(game_data_schema, data_view_settings, database, raw_data_service)
    game_players_service = GamePlayersService(
        player_reader, PlayerPredictor(game_data_schema, ml_client), model_repository, rotation_settings.weights
    )
    box_score_service = BoxScoreService(player_reader)
    prediction_error_service = PredictionErrorService(
        season_service, win_chance_service, game_players_service, box_score_service, model_repository
    )
    minutes_settings = load_minutes_settings(settings.config_file)
    plan_service = PlanService(
        rotation_settings,
        load_decision_settings(settings.config_file),
        minutes_settings,
        game_players_service,
        decisions_client,
    )
    plan_score_service = PlanScoreService(plan_service, game_players_service, win_chance_service, model_repository)
    plan_checks_service = PlanChecksService(plan_service, game_players_service)
    game_read_service = GameReadService(
        plan_score_service, game_players_service, win_chance_service, model_repository, minutes_settings
    )
    horizon_chance_service = HorizonChanceService(
        game_data_schema, data_view_settings, database, ml_client, model_repository, rotation_settings.weights
    )
    expected_wins_service = ExpectedWinsService(
        load_expected_wins_settings(settings.config_file),
        data_view_settings,
        season_service,
        horizon_chance_service,
        model_repository,
    )
    next_games_service = NextGamesService(
        load_next_games_settings(settings.config_file),
        data_view_settings,
        season_service,
        horizon_chance_service,
        game_players_service,
        plan_service,
        model_repository,
        decisions_client,
    )
    substitution_mdp_service = SubstitutionMdpService(
        rotation_settings,
        load_substitution_settings(settings.config_file),
        plan_service,
        game_players_service,
        decisions_client,
    )

    health_service = HealthService(
        settings.version,
        ml_client,
        decisions_client,
        settings.database,
        model_repository,
        [spec.name for spec in training_specs],
    )
    training_service = TrainingService(
        ml_client, model_repository, training_specs, game_data_schema, split_seasons, database
    )

    app.state.ml_client = ml_client
    app.state.decisions_client = decisions_client
    app.state.health_service = health_service
    app.state.preparation_service = preparation_service
    app.state.table_service = table_service
    app.state.injury_audit_service = injury_audit_service
    app.state.season_service = season_service
    app.state.win_chance_service = win_chance_service
    app.state.game_players_service = game_players_service
    app.state.prediction_error_service = prediction_error_service
    app.state.expected_wins_service = expected_wins_service
    app.state.plan_service = plan_service
    app.state.plan_score_service = plan_score_service
    app.state.plan_checks_service = plan_checks_service
    app.state.game_read_service = game_read_service
    app.state.next_games_service = next_games_service
    app.state.box_score_service = box_score_service
    app.state.substitution_mdp_service = substitution_mdp_service
    app.state.training_service = training_service
    app.state.model_repository = model_repository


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
        InvalidDataError: 422,
    }
    for error_class, status_code in statuses.items():
        app.add_exception_handler(error_class, error_handler(status_code))

    add_services(app, settings, ml_client, decisions_client)
    app.include_router(health.router)
    app.include_router(preparation.router)
    app.include_router(season.router)
    app.include_router(tables.router)
    app.include_router(win_chance.router)
    app.include_router(players.router)
    app.include_router(prediction_errors.router)
    app.include_router(expected_wins.router)
    app.include_router(plan.router)
    app.include_router(substitutions.router)
    app.include_router(game_read.router)
    app.include_router(next_games.router)
    app.include_router(priorities.router)
    app.include_router(training.router)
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
