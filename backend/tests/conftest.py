import json
import shutil
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

from ai.decision.choice_program import SEPARATOR, variable_name
from ai.decisions_client import DecisionsClient
from ai.ml_client import MlClient
from config import load_game_data_schema, load_training_specs
from db import connect
from errors import ModelNotFoundError
from main import create_app
from settings import Settings, load_settings

FIXTURE_RAW = Path(__file__).parent / "fixtures" / "raw"
CONFIG_FILE = Path(__file__).parents[1] / "config.yaml"
ALL_MODELS = ["game_result", "player_performance", "availability"]
SCHEMA = load_game_data_schema(CONFIG_FILE)
SCHEMA_FILE = Path(__file__).parents[2] / "database" / "init" / "schema.sql"
TABLES = ["games", "team_games", "player_games", "game_features", "player_features", "availability_features"]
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


def game_result_chances(rows: list[dict]) -> list[list[float]]:
    """Give each game a home chance that grows with the games played by the home team."""
    return [[0.4 + 0.002 * row["home_games_played"]] for row in rows]


def availability_chances(rows: list[dict]) -> list[list[float]]:
    """Give each player a chance that falls with his missed streak."""
    return [[1 / (1 + row["missed_streak"])] for row in rows]


def player_stats(rows: list[dict]) -> list[list[float]]:
    """Give each player his last-10 average of points, rebounds and assists."""
    return [[row["points_last10"], row["rebounds_total_last10"], row["assists_last10"]] for row in rows]


class FakeMlClient(MlClient):
    """The ML service without the network. It keeps the trained summaries in a dict and answers from fixed rules.

    A test can change the answer of a model with predictors[name], and reads the last rows sent in sent_rows[name].
    """

    def __init__(self) -> None:
        super().__init__("http://ml.test")
        self.models: dict[str, dict] = {}
        self.sent_rows: dict[str, list[dict]] = {}
        self.predictors: dict[str, Predictor] = {
            "game_result": game_result_chances,
            "player_performance": player_stats,
            "availability": availability_chances,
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
            "rows": {"train": 10, "validation": 5, "test": 5},
            "validation": scores,
            "test": scores,
        }
        self.models[request["name"]] = summary
        return summary

    def get_model(self, name: str) -> dict:
        if name not in self.models:
            raise ModelNotFoundError(name)
        return self.models[name]

    def list_models(self) -> list[dict]:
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


def choice_items(request: dict) -> list[dict]:
    """Rebuild the items of a plan problem from the variable names pick|<item>|<option> of its linear program."""
    items: dict[str, list[dict]] = {}
    for name in request["variables"]:
        _, item, option = name.split(SEPARATOR, 2)
        items.setdefault(item, []).append({"name": option, "value": request["maximize"].get(name, 0.0), "uses": {}})
    return [{"name": item, "options": options} for item, options in items.items()]


def first_five_start_program(request: dict) -> dict[str, int]:
    """Answer the plan problem as a linear program with the choices of first_five_start."""
    choices = first_five_start({"items": choice_items(request)})["choices"]
    chosen = {variable_name(item, option) for item, option in choices.items()}
    return {name: int(name in chosen) for name in request["variables"]}


# A problem with more variables than this gets no brute-force answer.
BRUTE_FORCE_LIMIT = 40


def remaining_bounds(variables: list[str], constraints: list[dict]) -> tuple[list[list[float]], list[list[float]]]:
    """Return the most and the least that the variables from position i on can add to each constraint."""
    count = len(variables)
    most = [[0.0] * (count + 1) for _ in constraints]
    least = [[0.0] * (count + 1) for _ in constraints]
    for c, constraint in enumerate(constraints):
        for i in range(count - 1, -1, -1):
            coefficient = constraint["terms"].get(variables[i], 0.0)
            most[c][i] = most[c][i + 1] + max(coefficient, 0.0)
            least[c][i] = least[c][i + 1] + min(coefficient, 0.0)
    return most, least


def can_hold(
    constraints: list[dict], sums: list[float], rest_max: list[list[float]], rest_min: list[list[float]], i: int
) -> bool:
    """Return False when a constraint can no longer hold, whatever the variables from position i on take."""
    for c, constraint in enumerate(constraints):
        if "lower" in constraint and sums[c] + rest_max[c][i] < constraint["lower"]:
            return False
        if "upper" in constraint and sums[c] + rest_min[c][i] > constraint["upper"]:
            return False
    return True


def brute_force_linear_program(variables: list[str], maximize: dict[str, float], constraints: list[dict]) -> dict:
    """Solve a small 0/1 linear program by search. Return the same answer as the decisions service.

    The search tries 1 and 0 for each variable in turn. It stops a branch when a constraint can no longer hold.
    """
    count = len(variables)
    rest_max, rest_min = remaining_bounds(variables, constraints)
    best: dict = {"objective": None, "values": None}
    chosen = [0] * count

    def search(i: int, sums: list[float], objective: float) -> None:
        if not can_hold(constraints, sums, rest_max, rest_min, i):
            return
        if i == count:
            if best["objective"] is None or objective > best["objective"]:
                best.update(objective=objective, values=dict(zip(variables, chosen, strict=True)))
            return
        for value in (1, 0):
            chosen[i] = value
            next_sums = [
                total + value * c["terms"].get(variables[i], 0.0) for total, c in zip(sums, constraints, strict=True)
            ]
            search(i + 1, next_sums, objective + value * maximize.get(variables[i], 0.0))

    started = perf_counter()
    search(0, [0.0] * len(constraints), 0.0)
    seconds = perf_counter() - started
    if best["values"] is None:
        return {"status": "infeasible", "objective": None, "values": None, "seconds": seconds}
    return {"status": "optimal", "objective": best["objective"], "values": best["values"], "seconds": seconds}


def program_kind(variables: list[str]) -> str:
    """Return the kind of a linear program: the prefix of its variable names ("pick" or "plays")."""
    return variables[0].split(SEPARATOR)[0].split("_")[0] if variables else ""


class FakeDecisionsClient(DecisionsClient):
    """The decisions service without the network.

    The genetic algorithm gets the answer of the function in answer, which takes the request (items, limits and
    settings) and returns the answer of the contract. By default it is first_five_start. The requests that the backend
    sent are in requests.

    The AHP answer has equal weights and the TOPSIS answer falls from the first row to the last. A linear program gets
    the answer that the test sets in program_answers, by kind ("pick" for the plan, "plays" for the rest plan). An
    answer is a function of the request that returns the values of the variables, or None for infeasible. By default
    the plan gets the choices of first_five_start. A kind with no answer is solved by search when the problem has at
    most BRUTE_FORCE_LIMIT variables, and is infeasible otherwise. The other requests are in calls, by kind.
    """

    def __init__(self) -> None:
        super().__init__("http://decisions.test")
        self.requests: list[dict] = []
        self.answer: Callable[[dict], dict] = first_five_start
        self.calls: dict[str, list[dict]] = {}
        self.program_answers: dict[str, Callable[[dict], dict[str, int] | None]] = {"pick": first_five_start_program}

    def _record(self, kind: str, request: dict) -> None:
        # The real client sends JSON, which has no NaN.
        json.dumps(request, allow_nan=False)
        self.calls.setdefault(kind, []).append(request)

    def ahp(self, comparisons: list[list[float]]) -> dict:
        self._record("ahp", {"comparisons": comparisons})
        size = len(comparisons)
        return {
            "weights": [1 / size] * size,
            "lambda_max": float(size),
            "consistency_index": 0.0,
            "consistency_ratio": 0.0,
            "consistent": True,
        }

    def topsis(self, matrix: list[list[float]], weights: list[float], benefit: list[bool]) -> list[float]:
        self._record("topsis", {"matrix": matrix, "weights": weights, "benefit": benefit})
        return [1 - i / (len(matrix) + 1) for i in range(len(matrix))]

    def linear_program(self, variables: list[str], maximize: dict[str, float], constraints: list[dict]) -> dict:
        request = {"variables": variables, "maximize": maximize, "constraints": constraints}
        kind = program_kind(variables)
        self._record(kind, request)
        answer = self.program_answers.get(kind)
        if answer is None and len(variables) <= BRUTE_FORCE_LIMIT:
            return brute_force_linear_program(variables, maximize, constraints)
        values = answer(request) if answer else None
        if values is None:
            return {"status": "infeasible", "objective": None, "values": None, "seconds": 0.002}
        objective = sum(maximize.get(name, 0.0) for name, value in values.items() if value)
        return {"status": "optimal", "objective": objective, "values": values, "seconds": 0.002}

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
    ml.models[name] = {
        "name": name,
        "table": spec.data,
        "features": features,
        "target": spec.target,
        "technique": spec.model,
        "parameters": {},
        "task": "regression" if len(spec.target) > 1 else "classification",
        "split": {"column": "season_start", "validation": 2022, "test": 2023},
        "rows": {"train": 10, "validation": 5, "test": 5},
        "validation": validation,
        "test": validation,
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
