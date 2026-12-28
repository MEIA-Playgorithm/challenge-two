"""Application settings, read once from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CORS_ORIGINS = "http://localhost:4173,http://localhost:5173"
# backend/src/settings.py: the backend folder is 1 folder up from the file's folder.
DEFAULT_CONFIG_FILE = Path(__file__).resolve().parents[1] / "config.yaml"
# The results of src/evaluate.py. They are in git, so the app shows them without a new evaluation.
DEFAULT_EVALUATION_FILE = Path(__file__).resolve().parents[1] / "evidence" / "decisions.json"
# The repository root is 2 folders up from the file's folder.
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "csv"
DEFAULT_ML_URL = "http://localhost:8001"
DEFAULT_DECISIONS_URL = "http://localhost:8002"


@dataclass(frozen=True)
class DatabaseSettings:
    host: str
    port: int
    name: str
    user: str
    password: str


@dataclass(frozen=True)
class Settings:
    app_name: str
    version: str
    cors_origins: list[str]
    host: str
    port: int
    data_dir: Path
    ml_url: str
    decisions_url: str
    config_file: Path
    evaluation_file: Path
    database: DatabaseSettings


def load_settings() -> Settings:
    origins = os.environ.get("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)
    return Settings(
        app_name=os.environ.get("APP_NAME", "Playgorithm"),
        version=os.environ.get("APP_VERSION", "0.1.0"),
        cors_origins=[origin.strip() for origin in origins.split(",") if origin.strip()],
        host=os.environ.get("APP_HOST", "127.0.0.1"),
        port=int(os.environ.get("APP_PORT", "8000")),
        data_dir=Path(os.environ.get("DATA_DIR", DEFAULT_DATA_DIR)),
        ml_url=os.environ.get("ML_URL", DEFAULT_ML_URL),
        decisions_url=os.environ.get("DECISIONS_URL", DEFAULT_DECISIONS_URL),
        config_file=Path(os.environ.get("CONFIG_FILE", DEFAULT_CONFIG_FILE)),
        evaluation_file=Path(os.environ.get("EVALUATION_FILE", DEFAULT_EVALUATION_FILE)),
        database=DatabaseSettings(
            host=os.environ.get("DATABASE_HOST", "localhost"),
            port=int(os.environ.get("DATABASE_PORT", "5432")),
            name=os.environ.get("DATABASE_NAME", "playgorithm_challengetwo"),
            user=os.environ.get("DATABASE_USER", "playgorithm"),
            password=os.environ.get("DATABASE_PASSWORD", "playgorithm"),
        ),
    )
