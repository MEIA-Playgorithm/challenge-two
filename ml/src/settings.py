"""Application settings, read once from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

# ml/src/settings.py: the repository root is 2 folders up from the file's folder.
DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[2] / "models"


@dataclass(frozen=True)
class DatabaseSettings:
    host: str
    port: int
    name: str
    user: str
    password: str


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    models_dir: Path
    database: DatabaseSettings


def load_settings() -> Settings:
    return Settings(
        host=os.environ.get("APP_HOST", "127.0.0.1"),
        port=int(os.environ.get("APP_PORT", "8001")),
        models_dir=Path(os.environ.get("MODELS_DIR", DEFAULT_MODELS_DIR)),
        database=DatabaseSettings(
            host=os.environ.get("DATABASE_HOST", "localhost"),
            port=int(os.environ.get("DATABASE_PORT", "5432")),
            name=os.environ.get("DATABASE_NAME", "playgorithm_challengetwo"),
            user=os.environ.get("DATABASE_USER", "playgorithm"),
            password=os.environ.get("DATABASE_PASSWORD", "playgorithm"),
        ),
    )
