from pathlib import Path

import numpy as np
import pytest
import yaml
from fastapi.testclient import TestClient
from psycopg import sql

from ai.training.scores import score
from conftest import (
    SCHEMA,
    TEST_DATABASE,
    FakeMlClient,
    copy_fixture_with_absences,
    fixture_config_text,
    make_settings,
    prepared_client,
)
from db import connect

TEAM = "1610612738"
GAME = "0022300048"


@pytest.fixture
def ml() -> FakeMlClient:
    return FakeMlClient()


@pytest.fixture
def season_client(tmp_path: Path, ml: FakeMlClient) -> TestClient:
    """The fixture games are in seasons 2021 to 2023: train 2021, validation 2022 and test 2023."""
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text())
    return prepared_client(make_settings(copy_fixture_with_absences(tmp_path), config), ml)


def games_of_seasons(*seasons: int) -> int:
    with connect(TEST_DATABASE) as conn:
        query = "SELECT COUNT(*) FROM game_features WHERE season_start = ANY(%s) AND home_margin IS NOT NULL"
        return conn.execute(query, (list(seasons),)).fetchall()[0][0]


def test_training_splits_the_rows_by_season(season_client: TestClient, ml: FakeMlClient) -> None:
    response = season_client.post("/training/models/game_result")

    assert response.status_code == 200, response.text
    body = response.json()
    train, validation, test = games_of_seasons(2021), games_of_seasons(2022), games_of_seasons(2023)
    assert body["rows"] == {"train": train, "validation": validation, "final": train + validation, "test": test}
    # The model that is scored on the validation season learns from the train season. The saved one learns from both.
    # The fits of the evidence also learn from the train season.
    assert [len(request["inputs"]) for request in ml.trained][:3] == [train, train + validation, train]
    assert (body["validation_season"], body["test_season"], body["first_season"]) == (2022, 2023, 2019)
    assert body["data"] == "game_features"
    assert body["algorithm"] == "linear_regression"
    assert body["targets"] == body["model"]["targets"] == ["home_margin"]
    assert set(body["validation"]) == {"mae_home_margin", "rmse_home_margin", "r2_home_margin", "mean_mae"}
    assert body["residual_std"]["home_margin"] > 0


@pytest.mark.parametrize(
    ("name", "table", "column"),
    [
        ("game_result", "game_features", "home_back_to_back"),
        ("player_performance", "player_features", "minutes_scale"),
        ("player_performance", "player_features", "similar_minutes"),
        ("player_performance", "player_features", "opponent_rate"),
    ],
)
def test_a_stored_feature_that_the_past_does_not_give_fails_the_leakage_check(
    season_client: TestClient, name: str, table: str, column: str
) -> None:
    def earlier_games_check() -> dict:
        body = season_client.post(f"/training/models/{name}").json()
        return body["evidence"][0]["leakage"][2]

    clean = earlier_games_check()
    with connect(TEST_DATABASE) as conn:
        query = sql.SQL("UPDATE {} SET {} = {} + 1 WHERE season_start = 2023")
        conn.execute(query.format(sql.Identifier(table), sql.Identifier(column), sql.Identifier(column)))
    leaking = earlier_games_check()

    assert clean["passed"], clean["detail"]
    assert not leaking["passed"]
    assert column in leaking["detail"]


def test_a_model_without_features_uses_every_model_column(tmp_path: Path, ml: FakeMlClient) -> None:
    config = yaml.safe_load(fixture_config_text())
    player_model = next(model for model in config["training"]["models"] if model["name"] == "player_performance")
    del player_model["features"]
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config, sort_keys=False))
    season_client = prepared_client(make_settings(copy_fixture_with_absences(tmp_path), path), ml)

    body = season_client.post("/training/models/player_performance").json()

    assert body["features"] == SCHEMA.player_feature_columns
    assert set(body["residual_std"]) == {"points", "rebounds_total", "assists", "minutes"}


def test_a_new_version_is_used_only_after_it_is_activated(season_client: TestClient, ml: FakeMlClient) -> None:
    first = season_client.post("/training/models/game_result").json()
    second = season_client.post("/training/models/game_result").json()
    assert (first["version"], first["active"]) == (1, True)
    assert (second["version"], second["active"]) == (2, False)

    chance = season_client.get(f"/season/{TEAM}/win-chance/{GAME}").json()
    assert chance["model_version"] == 1
    expected = season_client.get(f"/season/{TEAM}/games/{GAME}/expected-wins").json()

    activated = season_client.post("/training/models/game_result/versions/2/activate")
    # A change of the fake rule stands for a different model.
    ml.predictors["home_margin"] = lambda rows: [[30.0] for _ in rows]

    assert activated.status_code == 200
    assert (activated.json()["version"], activated.json()["active"]) == (2, True)
    assert season_client.get("/training/models/game_result").json()["version"] == 2
    assert season_client.get(f"/season/{TEAM}/win-chance/{GAME}").json()["model_version"] == 2
    assert season_client.get(f"/season/{TEAM}/games/{GAME}/expected-wins").json()["mean"] != expected["mean"]
    versions = season_client.get("/training/models/game_result/versions").json()
    assert [(model["version"], model["active"]) for model in versions] == [(2, True), (1, False)]


def test_the_models_are_listed_by_name_and_preparation_keeps_them(season_client: TestClient) -> None:
    assert season_client.get("/training/models").json() == []
    player = season_client.post("/training/models/player_performance").json()
    game = season_client.post("/training/models/game_result").json()

    season_client.post("/preparation")

    assert season_client.get("/training/models").json() == [game, player]


def test_unknown_names_and_versions_are_404(season_client: TestClient) -> None:
    season_client.post("/training/models/game_result")

    assert season_client.post("/training/models/missing").status_code == 404
    assert season_client.get("/training/models/missing").status_code == 404
    assert season_client.post("/training/models/game_result/versions/9/activate").status_code == 404
    # A failed activation keeps the active version.
    assert season_client.get("/training/models/game_result").json()["version"] == 1


def test_the_scores_of_a_regression() -> None:
    actual = np.array([[1.0, 5.0], [3.0, 5.0]])
    predicted = np.array([[2.0, 5.0], [3.0, 7.0]])

    assert score(["a", "b"], actual, predicted) == pytest.approx(
        {
            "mae_a": 0.5,
            "rmse_a": 0.5**0.5,
            "r2_a": 0.5,
            "mae_b": 1.0,
            "rmse_b": 2.0**0.5,
            "r2_b": 0.0,
            "mean_mae": 0.75,
        }
    )
