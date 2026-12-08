import random
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from db import connect
from main import create_app
from settings import Settings, load_settings

FEATURES = ["x1", "x2"]
SPLIT = {"column": "season", "validation": 2024, "test": 2025}
# The tests use their own database in the same server as the app database.
APP_DATABASE = load_settings().database
TEST_DATABASE = replace(APP_DATABASE, name="playgorithm_ml_test")


@pytest.fixture(scope="session", autouse=True)
def test_database() -> None:
    """Create the test database with one table, ml_rows: 5 seasons of 60 rows. win is 1 when x1 is high."""
    with connect(replace(APP_DATABASE, name="postgres")) as admin:
        admin.autocommit = True
        admin.execute("DROP DATABASE IF EXISTS playgorithm_ml_test WITH (FORCE)")
        admin.execute("CREATE DATABASE playgorithm_ml_test")
    generator = random.Random(1)
    with connect(TEST_DATABASE) as conn:
        conn.execute("CREATE TABLE ml_rows (season int, x1 float, x2 float, win int, points float, assists float)")
        for season in range(2021, 2026):
            for _ in range(60):
                x1 = generator.gauss(0, 1)
                x2 = generator.gauss(0, 1)
                win = int(x1 + generator.gauss(0, 0.5) > 0)
                conn.execute(
                    "INSERT INTO ml_rows VALUES (%s, %s, %s, %s, %s, %s)", (season, x1, x2, win, 3 * x1 + x2, x2 - x1)
                )


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    settings = Settings("127.0.0.1", 8001, tmp_path, TEST_DATABASE)
    return TestClient(create_app(settings))


def train_body(name: str = "win_model", **changes: object) -> dict:
    body = {
        "name": name,
        "table": "ml_rows",
        "features": FEATURES,
        "target": ["win"],
        "technique": "logistic_regression",
        "parameters": {},
        "split": SPLIT,
    }
    return {**body, **changes}
