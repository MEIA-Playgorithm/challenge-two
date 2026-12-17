from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import (
    SCHEMA,
    FakeMlClient,
    copy_fixture_with_absences,
    fixture_config_text,
    make_settings,
    prepared_client,
)

GAME_RESULT: dict[str, Any] = {
    "name": "game_result",
    "data": "game_features",
    "target": ["home_win"],
    "model": "logistic_regression",
    "parameters": {"C": 0.5},
}
PLAYER = {
    "name": "player_performance",
    "data": "player_features",
    "target": ["points", "rebounds_total", "assists"],
    "model": "ridge",
    "parameters": {},
}


@pytest.fixture
def ml() -> FakeMlClient:
    return FakeMlClient()


@pytest.fixture
def season_client(tmp_path: Path, ml: FakeMlClient) -> TestClient:
    """The fixture games are in seasons 2021 to 2023: train 2021, validation 2022 and test 2023."""
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text())
    return prepared_client(make_settings(copy_fixture_with_absences(tmp_path), config), ml)


def test_training_sends_the_spec_with_the_features_and_the_split_to_the_ml_service(
    season_client: TestClient, ml: FakeMlClient
) -> None:
    response = season_client.post("/training", json=GAME_RESULT)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body == ml.models["game_result"]
    assert body["table"] == "game_features"
    assert body["features"] == SCHEMA.model_columns
    assert body["split"]["first"] is None
    assert body["split"]["exclude"] == []
    assert body["target"] == ["home_win"]
    assert (body["technique"], body["parameters"]) == ("logistic_regression", {"C": 0.5})


def test_training_sends_the_features_and_the_seasons_of_the_spec(season_client: TestClient) -> None:
    spec = {
        **GAME_RESULT,
        "features": ["diff_season_margin", "diff_plan"],
        "first_season": 2021,
        "exclude_seasons": [2020],
    }

    body = season_client.post("/training", json=spec).json()

    assert body["features"] == ["diff_season_margin", "diff_plan"]
    assert (body["split"]["first"], body["split"]["exclude"]) == (2021, [2020])


def test_training_refuses_a_feature_that_is_not_a_model_column(season_client: TestClient) -> None:
    response = season_client.post("/training", json={**GAME_RESULT, "features": ["home_margin"]})

    assert response.status_code == 422


def test_training_a_regressor_sends_the_player_features(season_client: TestClient) -> None:
    response = season_client.post("/training", json=PLAYER)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["features"] == SCHEMA.player_feature_columns
    assert set(body["validation"]) == {"mae_points", "mae_rebounds_total", "mae_assists"}


def test_the_models_are_listed_by_name_and_read_one_by_one(season_client: TestClient) -> None:
    assert season_client.get("/training/models").json() == []
    season_client.post("/training", json=PLAYER)
    first = season_client.post("/training", json=GAME_RESULT).json()

    listed = season_client.get("/training/models").json()
    one = season_client.get("/training/models/game_result")

    assert [model["name"] for model in listed] == ["game_result", "player_performance"]
    assert one.status_code == 200
    assert one.json() == first


def test_a_model_that_was_not_trained_is_404(season_client: TestClient) -> None:
    response = season_client.get("/training/models/missing")

    assert response.status_code == 404
    assert "missing" in response.json()["detail"]


@pytest.mark.parametrize(
    "change",
    [
        {"name": "../outside"},
        {"model": "neural_network"},
        {"data": "games"},
        {"target": []},
    ],
)
def test_a_bad_spec_is_422(season_client: TestClient, change: dict) -> None:
    assert season_client.post("/training", json={**GAME_RESULT, **change}).status_code == 422
