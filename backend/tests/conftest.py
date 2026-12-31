import json
import os
import shutil
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

from ai.decisions_client import DecisionsClient
from ai.ml_client import MlClient, without_nan
from config import load_game_data_schema
from db import connect
from main import create_app
from settings import Settings, load_settings

FIXTURE_RAW = Path(__file__).parent / "fixtures" / "raw"
CONFIG_FILE = Path(__file__).parents[1] / "config.yaml"
ALL_MODELS = ["game_result", "player_performance"]
SCHEMA = load_game_data_schema(CONFIG_FILE)
SCHEMA_FILE = Path(__file__).parents[2] / "database" / "init" / "schema.sql"
TABLES = [
    "games",
    "team_games",
    "player_games",
    "game_features",
    "player_features",
    "schedule",
    "teams",
    "injury_reports",
    "injury_audit",
    "model_versions",
]
# The tests use their own database in the same server as the app database. Set TEST_DATABASE_NAME to run parts of the
# suite at the same time, each part with its own database.
APP_DATABASE = load_settings().database
ADMIN_DATABASE = replace(APP_DATABASE, name="postgres")
TEST_DATABASE = replace(APP_DATABASE, name=os.environ.get("TEST_DATABASE_NAME", "playgorithm_challengetwo_test"))


@pytest.fixture(scope="session", autouse=True)
def test_database() -> None:
    """Create the test database with the tables of database/init/schema.sql."""
    with connect(ADMIN_DATABASE) as admin:
        admin.autocommit = True
        name = sql.Identifier(TEST_DATABASE.name)
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(name))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(name))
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
        evaluation_file=data_dir / "evidence" / "decisions.json",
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
    return [[-3.0 + 0.1 * row.get("home_games_played", 0)] for row in rows]


def player_stats(rows: list[dict]) -> list[list[float]]:
    """Give each player his usual points, rebounds and assists."""
    stats = ["points", "rebounds_total", "assists"]
    return [[row.get(f"{stat}_decay12") or 0.0 for stat in stats] for row in rows]


def player_minutes(rows: list[dict]) -> list[list[float]]:
    """Give each player his usual minutes. They are the first step of the player model."""
    return [[row.get("minutes_decay12") or 0.0] for row in rows]


class FakeMlClient(MlClient):
    """The ML service without the network. It keeps nothing: a model is a plain dict, and predict uses fixed rules.

    The rules are in predictors, by the first target of the model. The training requests are in trained.
    """

    def __init__(self) -> None:
        super().__init__("http://ml.test")
        self.trained: list[dict] = []
        self.predictors: dict[str, Predictor] = {
            "home_margin": game_result_margins,
            "points": player_stats,
            "minutes": player_minutes,
        }

    def train(
        self,
        algorithm: str,
        features: list[str],
        targets: list[str],
        inputs: list[list[float]],
        outputs: list[list[float]],
        parameters: dict[str, float] | None = None,
        task: str | None = None,
    ) -> dict:
        self.trained.append({"targets": targets, "inputs": without_nan(inputs), "outputs": without_nan(outputs)})
        return {
            "algorithm": algorithm,
            "features": features,
            "targets": targets,
            "feature_means": [0.0] * len(features),
            "intercepts": [1.0] * len(targets),
            "coefficients": [[0.5] * len(features) for _ in targets],
        }

    def predict(self, model: dict, inputs: list[list[float]]) -> list[list[float]]:
        rows = [dict(zip(model["features"], row, strict=True)) for row in without_nan(inputs)]
        return self.predictors[model["targets"][0]](rows)

    def train_clusters(self, features: list[str], inputs: list[list[float]], clusters: int) -> dict:
        """Group the rows by their rebounds, assists and shots from 3: 1 centre for the highest row of each stat."""
        rows = pd.DataFrame(inputs, columns=features)
        json.dumps(inputs, allow_nan=False)
        tops = [rows.loc[rows[stat].idxmax()].tolist() for stat in ("rebounds", "assists", "three_share")]
        return {
            "algorithm": "k_means",
            "features": features,
            "centres": tops[:clusters],
            # The map of the fake: minus the rebounds, then minus the assists.
            "axes": [[-float(name == stat) for name in features] for stat in ("rebounds", "assists")],
        }

    def predict_clusters(self, model: dict, inputs: list[list[float]]) -> tuple[list[int], list[list[float]]]:
        json.dumps(inputs, allow_nan=False)
        rows = np.array(inputs)
        distances = ((rows[:, None] - np.array(model["centres"])[None]) ** 2).sum(axis=2)
        return distances.argmin(axis=1).tolist(), (rows @ np.array(model["axes"]).T).tolist()

    def check(self, timeout: float) -> None:
        """The fake service is always up."""


def first_five_start(request: dict) -> dict:
    """Answer the plan problem: the first 5 items that can start take the slots G, G, F, F and C at the lowest minutes.

    The other items go to the bench. The answer has no search: it only checks that the backend reads the choices.
    """
    slots = ["G", "G", "F", "F", "C"]
    choices = {}
    objective = 0.0
    for item in request["items"]:
        options = {option["name"]: option for option in item["options"]}
        starts = [name for name in options if slots and name.startswith(f"start_{slots[0]}_")]
        if starts:
            slots.pop(0)
            name = min(starts, key=lambda start: int(start.split("_")[2]))
        else:
            name = "bench" if "bench" in options else next(iter(options))
        choices[item["name"]] = name
        objective += options[name]["value"]
    return {"choices": choices, "value": objective, "feasible": True, "history": [objective]}


class FakeDecisionsClient(DecisionsClient):
    """The decisions service without the network.

    The genetic algorithm gets the answer of the function in answer, which takes the request (items and limits) and
    returns the answer of the contract. By default it is first_five_start. The requests that the backend sent are in
    requests. The MDP is solved here, so the lineups of the tests are real ones. Its requests are in mdp_requests.
    """

    def __init__(self) -> None:
        super().__init__("http://decisions.test")
        self.requests: list[dict] = []
        self.mdp_requests: list[dict] = []
        self.answer: Callable[[dict], dict] = first_five_start

    def check(self, timeout: float) -> None:
        """The fake service is always up."""

    def genetic_algorithm(self, items: list[dict], limits: list[dict]) -> dict:
        request = {"items": items, "limits": limits}
        # The real client sends JSON, which has no NaN.
        json.dumps(request, allow_nan=False)
        self.requests.append(request)
        return self.answer(request)

    def mdp(self, start: str, states: dict[str, dict]) -> dict:
        json.dumps(states, allow_nan=False)
        self.mdp_requests.append({"start": start, "states": states})
        policy = {}
        values = {}
        # The backend writes each state before its next states, so the reverse order solves the last ones first.
        for state, actions in reversed(states.items()):
            action_values = {
                name: action["reward"] + sum(chance * values[after] for after, chance in action["next"].items())
                for name, action in actions.items()
            }
            policy[state] = max(action_values, key=lambda name: action_values[name])
            values[state] = action_values[policy[state]]
        return {"policy": policy, "values": values}


def train_default_models(client: TestClient, names: list[str]) -> None:
    """Train the models of the config file with these names on the data of the client, with the training route."""
    for name in names:
        response = client.post(f"/training/models/{name}")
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
    """Build the app, fill the tables and train the 2 models of the config file on its data."""
    client = prepared_client(settings, decisions=decisions)
    train_default_models(client, ALL_MODELS)
    return client


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    return prepared_client(make_settings(FIXTURE_RAW))
