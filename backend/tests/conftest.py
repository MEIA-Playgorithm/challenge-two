import json
import shutil
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

from ai.decisions_client import DecisionsClient
from ai.ml_client import MlClient
from config import load_game_data_schema, load_training_specs
from db import connect
from errors import ModelNotFoundError
from main import create_app
from settings import Settings, load_settings

FIXTURE_RAW = Path(__file__).parent / "fixtures" / "raw"
CONFIG_FILE = Path(__file__).parents[1] / "config.yaml"
ALL_MODELS = ["game_result", "player_performance", "availability", "player_minutes"]
SCHEMA = load_game_data_schema(CONFIG_FILE)
SCHEMA_FILE = Path(__file__).parents[2] / "database" / "init" / "schema.sql"
TABLES = [
    "games",
    "team_games",
    "player_games",
    "game_features",
    "player_features",
    "availability_features",
    "schedule",
    "teams",
    "injury_reports",
    "injury_audit",
]
# The tests use their own database in the same server as the app database.
APP_DATABASE = load_settings().database
ADMIN_DATABASE = replace(APP_DATABASE, name="postgres")
TEST_DATABASE = replace(APP_DATABASE, name="playgorithm_challengetwo_test")


@pytest.fixture(scope="session", autouse=True)
def test_database() -> None:
    """Create the test database with the tables of database/init/schema.sql."""
    with connect(ADMIN_DATABASE) as admin:
        admin.autocommit = True
        admin.execute("DROP DATABASE IF EXISTS playgorithm_challengetwo_test WITH (FORCE)")
        admin.execute("CREATE DATABASE playgorithm_challengetwo_test")
    with connect(TEST_DATABASE) as conn:
        conn.execute(SCHEMA_FILE.read_bytes())


@pytest.fixture(autouse=True)
def empty_tables(test_database: None) -> None:
    """Start each test with empty tables."""
    with connect(TEST_DATABASE) as conn:
        conn.execute(sql.SQL("TRUNCATE {}").format(sql.SQL(", ").join(sql.Identifier(table) for table in TABLES)))


def make_settings(data_dir: Path, config_file: Path = CONFIG_FILE) -> Settings:
    return Settings(
        app_name="Playgorithm",
        version="test",
        cors_origins=[],
        host="127.0.0.1",
        port=8000,
        data_dir=data_dir,
        ml_url="http://ml.test",
        decisions_url="http://decisions.test",
        config_file=config_file,
        database=TEST_DATABASE,
    )


def copy_fixture_with_absences(tmp_path: Path) -> Path:
    """Copy the fixture data. Blank the minutes of every second row of the players of the other teams.

    The team 1610612738 keeps all its rows. Each season then has listed players that did not play.
    """
    data_dir = tmp_path / "data"
    shutil.copytree(FIXTURE_RAW, data_dir)
    path = data_dir / SCHEMA.player_statistics_file
    statistics = pd.read_csv(path, dtype=str, keep_default_na=False)
    other_team = statistics["playerteamId"] != "1610612738"
    statistics.loc[other_team & (statistics.index % 2 == 0), "numMinutes"] = ""
    statistics.to_csv(path, index=False)
    return data_dir


def fixture_config_text(last_season: int = 2023) -> str:
    """Return the config text for the fixture games, in the seasons 2021 to 2023: train 2021, validation 2022, test 2023."""
    text = CONFIG_FILE.read_text(encoding="utf-8").replace("last_season: 2025", f"last_season: {last_season}")
    return text.replace("validation_season: 2024", "validation_season: 2022").replace(
        "test_season: 2025", "test_season: 2023"
    )


Predictor = Callable[[list[dict]], list[list[float]]]


def game_result_margins(rows: list[dict]) -> list[list[float]]:
    """Give each game a home margin that grows with the games played by the home team."""
    return [[-3.0 + 0.1 * row["home_games_played"]] for row in rows]


def player_minutes(rows: list[dict]) -> list[list[float]]:
    """Give each player his last-10 average of minutes."""
    return [[row["minutes_last10"] or 0.0] for row in rows]


def availability_chances(rows: list[dict]) -> list[list[float]]:
    """Give each player a chance that falls with his missed streak."""
    return [[1 / (1 + row["missed_streak"])] for row in rows]


def player_stats(rows: list[dict]) -> list[list[float]]:
    """Give each player his last-10 average of points, rebounds and assists."""
    return [[row["points_last10"], row["rebounds_total_last10"], row["assists_last10"]] for row in rows]


def fitted_details(features: list[str], target: list[str], *, regression: bool) -> dict:
    """Return the residual spread, the coefficients and the feature means of a fake linear model."""
    return {
        "residual_std": dict.fromkeys(target, 12.0) if regression else {},
        "coefficients": {name: {"intercept": 1.0} | dict.fromkeys(features, 0.5) for name in target},
        "feature_means": dict.fromkeys(features, 0.0),
    }


class FakeMlClient(MlClient):
    """The ML service without the network. It keeps the trained summaries in a dict and answers from fixed rules.

    A test can change the answer of a model with predictors[name], and reads the last rows sent in sent_rows[name].
    """

    def __init__(self) -> None:
        super().__init__("http://ml.test")
        self.models: dict[str, dict] = {}
        self.sent_rows: dict[str, list[dict]] = {}
        self.predictors: dict[str, Predictor] = {
            "game_result": game_result_margins,
            "player_performance": player_stats,
            "availability": availability_chances,
            "player_minutes": player_minutes,
        }

    def train(self, request: dict) -> dict:
        regression = request["technique"] in ["linear_regression", "ridge", "lasso"]
        scores = (
            {f"mae_{target}": 2.0 for target in request["target"]} if regression else {"log_loss": 0.6, "accuracy": 0.6}
        )
        summary = {
            "name": request["name"],
            "table": request["table"],
            "features": request["features"],
            "target": request["target"],
            "technique": request["technique"],
            "parameters": request["parameters"],
            "task": "regression" if regression else "classification",
            "split": request["split"],
            "rows": {"train": 10, "validation": 5, "final": 15, "test": 5},
            "validation": scores,
            "test": scores,
            **fitted_details(request["features"], request["target"], regression=regression),
        }
        self.models[request["name"]] = summary
        return summary

    def get_model(self, name: str) -> dict:
        if name not in self.models:
            raise ModelNotFoundError(name)
        return self.models[name]

    def list_models(self, timeout: float | None = None) -> list[dict]:
        return [self.models[name] for name in sorted(self.models)]

    def predict(self, name: str, rows: list[dict]) -> list[list[float]]:
        self.get_model(name)
        # The real client sends JSON, which has no NaN.
        json.dumps(rows, allow_nan=False)
        self.sent_rows[name] = rows
        return self.predictors[name](rows)


def first_five_start(request: dict) -> dict:
    """Answer the plan problem: the first 5 items start in the slots G, G, F, F and C at their lowest start minutes.

    The other items go to the bench. The answer has no search: it only checks that the backend reads the choices.
    """
    slots = ["G", "G", "F", "F", "C"]
    choices = {}
    objective = 0.0
    for i, item in enumerate(request["items"]):
        options = {option["name"]: option for option in item["options"]}
        if i < len(slots):
            starts = [name for name in options if name.startswith(f"start_{slots[i]}_")]
            name = min(starts, key=lambda start: int(start.split("_")[2])) if starts else next(iter(options))
        else:
            name = "bench" if "bench" in options else next(iter(options))
        choices[item["name"]] = name
        objective += options[name]["value"]
    return {"choices": choices, "objective": objective, "feasible": True, "history": [objective], "seconds": 0.002}


class FakeDecisionsClient(DecisionsClient):
    """The decisions service without the network.

    The genetic algorithm gets the answer of the function in answer, which takes the request (items, limits and
    settings) and returns the answer of the contract. By default it is first_five_start. The requests that the backend
    sent are in requests.
    """

    def __init__(self) -> None:
        super().__init__("http://decisions.test")
        self.requests: list[dict] = []
        self.answer: Callable[[dict], dict] = first_five_start

    def check(self, timeout: float) -> None:
        """The fake service is always up."""

    def genetic_algorithm(self, items: list[dict], limits: list[dict], settings: dict) -> dict:
        request = {"items": items, "limits": limits, "settings": settings}
        # The real client sends JSON, which has no NaN.
        json.dumps(request, allow_nan=False)
        self.requests.append(request)
        return self.answer(request)


def add_stub_model(
    ml: FakeMlClient, name: str, features: list[str], validation: dict[str, float], predictor: Predictor
) -> None:
    """Store a model with the technique and target of the default spec of the name, and answer with the predictor."""
    spec = next(spec for spec in load_training_specs(CONFIG_FILE) if spec.name == name)
    regression = spec.model in ["linear_regression", "ridge", "lasso"]
    ml.models[name] = {
        "name": name,
        "table": spec.data,
        "features": features,
        "target": spec.target,
        "technique": spec.model,
        "parameters": {},
        "task": "regression" if regression else "classification",
        "split": {"column": "season_start", "validation": 2022, "test": 2023},
        "rows": {"train": 10, "validation": 5, "final": 15, "test": 5},
        "validation": validation,
        "test": validation,
        **fitted_details(features, spec.target, regression=regression),
    }
    ml.predictors[name] = predictor


def train_default_models(client: TestClient, names: list[str]) -> None:
    """Train the models of the config file with these names on the data of the client, with the training route."""
    for spec in load_training_specs(CONFIG_FILE):
        if spec.name not in names:
            continue
        response = client.post("/training", json=spec.model_dump())
        assert response.status_code == 200, response.text


def prepared_client(
    settings: Settings, ml: FakeMlClient | None = None, decisions: FakeDecisionsClient | None = None
) -> TestClient:
    """Build the app with a fake ML service and a fake decisions service. Fill the tables from the raw data, with the preparation route."""
    client = TestClient(create_app(settings, ml or FakeMlClient(), decisions or FakeDecisionsClient()))
    response = client.post("/preparation")
    assert response.status_code == 200, response.text
    return client


def trained_client(settings: Settings, decisions: FakeDecisionsClient | None = None) -> TestClient:
    """Build the app, fill the tables and train the 3 models of the config file on its data."""
    client = prepared_client(settings, decisions=decisions)
    train_default_models(client, ALL_MODELS)
    return client


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    return prepared_client(make_settings(FIXTURE_RAW))
