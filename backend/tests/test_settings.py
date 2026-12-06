from pathlib import Path

import pytest

from settings import load_settings

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_load_settings_defaults_host_and_port(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_HOST", raising=False)
    monkeypatch.delenv("APP_PORT", raising=False)

    settings = load_settings()

    assert settings.host == "127.0.0.1"
    assert settings.port == 8000


def test_load_settings_data_dir_defaults_to_the_repository_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATA_DIR", raising=False)

    settings = load_settings()

    assert settings.data_dir == REPO_ROOT / "data" / "csv"


def test_load_settings_reads_data_dir_from_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))

    settings = load_settings()

    assert settings.data_dir == tmp_path / "data"


def test_load_settings_ml_url_defaults_to_the_local_service(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ML_URL", raising=False)

    assert load_settings().ml_url == "http://localhost:8001"


def test_load_settings_reads_ml_url_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ML_URL", "http://ml:8001")

    assert load_settings().ml_url == "http://ml:8001"


def test_load_settings_decisions_url_defaults_to_the_local_service(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DECISIONS_URL", raising=False)

    assert load_settings().decisions_url == "http://localhost:8002"


def test_load_settings_reads_decisions_url_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DECISIONS_URL", "http://decisions:8002")

    assert load_settings().decisions_url == "http://decisions:8002"
