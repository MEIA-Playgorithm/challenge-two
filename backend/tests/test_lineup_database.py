import pytest
from fastapi.testclient import TestClient

from ai.prediction.lineup_service import LineupService
from ai.training.model_repository import ModelRepository
from ai.training.training import ModelVersion
from conftest import TEST_DATABASE
from db import connect
from errors import InvalidDataError


def test_saved_historical_coefficients_use_prior_roster_and_ignore_requested_game_starters(
    client: TestClient,
) -> None:
    del client
    repository = ModelRepository(TEST_DATABASE)
    model = ModelVersion(
        name="starting_fives",
        data="games",
        algorithm="ridge",
        features=["player:370", "player:future"],
        targets=["home_margin"],
        first_season=2021,
        validation_season=2022,
        test_season=2023,
        rows={},
        validation={},
        test={},
        residual_std={},
        model={"features": ["player:370", "player:future"], "coefficients": [[2.5, 99.0]]},
        evidence=[{"lineups": {"training_last_season": 2022, "training_last_day": "2023-04-15"}}],
    )
    repository.save(model)
    with connect(TEST_DATABASE) as conn:
        conn.execute(
            "INSERT INTO player_games (game_id, player_id, team_id, minutes, starting_position) VALUES (%s, %s, %s, %s, %s)",
            ("0022300001", "future", "1610612737", 40, "G"),
        )
    service = LineupService(repository, TEST_DATABASE)
    assert service.coefficients("1610612737", "0022300001") == {"370": 2.5}
    with connect(TEST_DATABASE) as conn:
        earlier = conn.execute(
            "SELECT game_id FROM games WHERE season_start = 2022 AND (home_team_id = %s OR away_team_id = %s) ORDER BY game_id LIMIT 1",
            ("1610612737", "1610612737"),
        ).fetchone()
    assert earlier is not None
    assert service.coefficients("1610612737", earlier[0]) == {}
    with pytest.raises(InvalidDataError, match="No played or scheduled game"):
        service.coefficients("not-a-team", "0022300001")
