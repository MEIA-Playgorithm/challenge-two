from dataclasses import replace
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from conftest import (
    FIXTURE_RAW,
    TEST_DATABASE,
    FakeDecisionsClient,
    FakeMlClient,
    fixture_config_text,
    make_settings,
    train_default_models,
)
from main import create_app

ALL_DOWN = {"ml": False, "decisions": False, "database": False}


class DownMlClient(FakeMlClient):
    def check(self, timeout: float) -> None:
        raise httpx.ConnectError("down")


class DownDecisionsClient(FakeDecisionsClient):
    def check(self, timeout: float) -> None:
        raise httpx.ConnectError("down")


def test_health_route_is_ok_when_every_service_runs_and_lists_the_active_models(tmp_path: Path) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text())
    client = TestClient(create_app(make_settings(FIXTURE_RAW, config), FakeMlClient(), FakeDecisionsClient()))
    client.post("/preparation")
    train_default_models(client, ["game_result"])

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": "test",
        "services": {"ml": True, "decisions": True, "database": True},
        "models": {
            "game_result": True,
            "player_performance": False,
            "player_roles": False,
            "player_production": False,
            "starting_fives": False,
            "player_availability": False,
            "game_win": False,
        },
    }


def test_health_route_is_degraded_when_the_ml_service_is_down() -> None:
    client = TestClient(create_app(make_settings(FIXTURE_RAW), DownMlClient(), FakeDecisionsClient()))

    body = client.get("/health").json()

    assert body["status"] == "degraded"
    assert body["services"] == {"ml": False, "decisions": True, "database": True}
    assert body["models"] == {
        "game_result": False,
        "player_performance": False,
        "player_roles": False,
        "player_production": False,
        "starting_fives": False,
        "player_availability": False,
        "game_win": False,
    }


def test_health_route_is_degraded_when_the_decisions_service_is_down() -> None:
    client = TestClient(create_app(make_settings(FIXTURE_RAW), FakeMlClient(), DownDecisionsClient()))

    body = client.get("/health").json()

    assert body["status"] == "degraded"
    assert body["services"] == {"ml": True, "decisions": False, "database": True}


def test_health_route_is_degraded_when_the_database_is_down() -> None:
    settings = replace(make_settings(FIXTURE_RAW), database=replace(TEST_DATABASE, port=1))
    client = TestClient(create_app(settings, FakeMlClient(), FakeDecisionsClient()))

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
    assert response.json()["services"] == {"ml": True, "decisions": True, "database": False}


def test_health_route_answers_when_every_service_is_down() -> None:
    settings = replace(make_settings(FIXTURE_RAW), database=replace(TEST_DATABASE, port=1))
    client = TestClient(create_app(settings, DownMlClient(), DownDecisionsClient()))

    body = client.get("/health").json()

    assert body["status"] == "degraded"
    assert body["services"] == ALL_DOWN
