from pathlib import Path

from fastapi.testclient import TestClient

from conftest import FIXTURE_RAW, FakeDecisionsClient, FakeMlClient, make_settings
from data.health import HealthService
from main import create_app


def test_health_service_reports_ok() -> None:
    health = HealthService(version="test").check()

    assert health.status == "ok"
    assert health.version == "test"


def test_health_route_returns_status_and_version(tmp_path: Path) -> None:
    client = TestClient(create_app(make_settings(FIXTURE_RAW), FakeMlClient(), FakeDecisionsClient()))

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "test"}
