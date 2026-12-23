"""The shapes of the answers of the season routes. The frontend types in frontend/src/api are the contract."""

from datetime import date, timedelta
from pathlib import Path
from statistics import NormalDist

import pytest
from fastapi.testclient import TestClient

from ai.prediction.game_players_service import eighty_percent_range, value_per_minute, weighted_production
from ai.prediction.prediction import PlayerPrediction, Range
from conftest import copy_fixture_with_absences, fixture_config_text, make_settings, trained_client

TEAM = "1610612738"
OTHER_TEAM = "1610612737"
GAME = "0022300048"
WEIGHTS = {"points": 1.0, "rebounds_total": 1.2, "assists": 1.5}


def make_client(tmp_path: Path) -> TestClient:
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text())
    return trained_client(make_settings(copy_fixture_with_absences(tmp_path), config))


def test_the_range_is_1_28_times_1_25_mae_on_each_side_and_not_below_0() -> None:
    assert eighty_percent_range(10.0, 2.0) == Range(value=10.0, low=10.0 - 3.2, high=10.0 + 3.2)
    assert eighty_percent_range(1.0, 2.0).low == 0.0


def test_the_value_per_minute_is_the_weighted_production_over_the_minutes() -> None:
    prediction = PlayerPrediction(points=20.0, rebounds=5.0, assists=5.0, source="model")

    assert weighted_production(prediction, WEIGHTS) == pytest.approx(33.5)
    assert value_per_minute(prediction, 30.0, WEIGHTS) == pytest.approx(33.5 / 30)
    assert value_per_minute(None, 30.0, WEIGHTS) is None
    assert value_per_minute(prediction, None, WEIGHTS) is None
    assert value_per_minute(prediction, 0.0, WEIGHTS) is None


def test_the_games_route_names_the_team_and_every_opponent(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    body = client.get(f"/season/{TEAM}/games").json()

    opponents = {game["opponent_id"] for game in body["games"]}
    assert set(body["teams"]) == {TEAM, *opponents}
    for team in body["teams"].values():
        assert set(team) == {"city", "name", "abbr"}
        assert team["city"]
        assert team["name"]
    # The abbreviation comes from the teams table, without spaces. An opponent without a row in it has an empty abbr.
    assert body["teams"][TEAM]["abbr"] == "BOS"
    assert body["teams"][OTHER_TEAM]["abbr"] == "ATL"


def test_the_win_chance_route_has_the_cutoff_and_drivers_that_add_up_to_the_margin(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    games = client.get(f"/season/{TEAM}/games").json()["games"]
    game = next(game for game in games if game["game_id"] == GAME)

    body = client.get(f"/season/{TEAM}/win-chance/{GAME}").json()

    assert set(body) == {
        "game_id",
        "home",
        "win_probability",
        "margin",
        "sigma",
        "algorithm",
        "model_version",
        "cutoff",
        "drivers",
        "intercept",
    }
    assert body["cutoff"] == (date.fromisoformat(game["date"]) - timedelta(days=1)).isoformat()
    assert 0 < len(body["drivers"]) <= 5
    assert body["intercept"] + sum(driver["points"] for driver in body["drivers"]) == pytest.approx(
        body["margin"], abs=0.02
    )
    # The chance is the normal chance of a margin above 0, with the residual spread of the model.
    assert body["model_version"] == 1
    assert body["win_probability"] == pytest.approx(1 - NormalDist(body["margin"], body["sigma"]).cdf(0), abs=1e-3)


def test_the_players_route_has_the_fields_of_the_frontend(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    games = client.get(f"/season/{TEAM}/games").json()["games"]
    game = next(game for game in games if game["game_id"] == GAME)

    body = client.get(f"/season/{TEAM}/games/{GAME}/players").json()
    players = body["players"]
    assert body["algorithm"] == "ridge"
    assert body["model_versions"] == {"player_performance": 1, "player_minutes": 1}
    minutes_mae = client.get("/training/models/player_minutes").json()["validation"]["mae_minutes"]
    points_mae = client.get("/training/models/player_performance").json()["validation"]["mae_points"]

    cutoff = (date.fromisoformat(game["date"]) - timedelta(days=1)).isoformat()
    assert players
    for player in players:
        assert "plus_minus_per_48" not in player
        assert player["status"] in {None, "Out", "Probable", "Doubtful", "Questionable"}
        assert player["role"] is None
        if player["prediction"] is not None and player["prediction"]["source"] == "model":
            # The fake minutes model gives the last-10 average of minutes.
            minutes = player["minutes_prediction"]
            assert minutes["low"] <= minutes["value"] <= minutes["high"]
            assert minutes["high"] == pytest.approx(minutes["value"] + 1.28 * 1.25 * minutes_mae, abs=0.01)
        assert player["cutoff"] == cutoff
        if player["prediction"] is None:
            assert player["ranges"] is None
            assert player["value_per_minute"] is None
            continue
        prediction = player["prediction"]
        for stat in ["points", "rebounds", "assists"]:
            stat_range = player["ranges"][stat]
            assert stat_range["value"] == prediction[stat]
            assert 0.0 <= stat_range["low"] <= stat_range["value"] <= stat_range["high"]
        if player["spread"] is not None:
            assert player["ranges"]["points"]["high"] == pytest.approx(prediction["points"] + 1.28 * 1.25 * points_mae)
        if player["minutes"]:
            expected = weighted_production(PlayerPrediction(**prediction), WEIGHTS) / player["minutes"]
            assert player["value_per_minute"] == pytest.approx(expected)


def test_the_expected_wins_route_gives_the_chance_of_the_target(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    url = f"/season/{TEAM}/games/{GAME}/expected-wins"

    plain = client.get(url).json()
    first = plain["distribution"][0]["wins"]
    last = plain["distribution"][-1]["wins"]
    everything = client.get(url, params={"target": first}).json()
    nothing = client.get(url, params={"target": last + 1}).json()
    only_last = client.get(url, params={"target": last}).json()

    assert plain["target_probability"] is None
    assert plain["sigma"] == 0.0
    assert everything["target_probability"] == pytest.approx(1.0)
    assert nothing["target_probability"] == 0.0
    assert only_last["target_probability"] == pytest.approx(plain["distribution"][-1]["exact"])
    assert {key: value for key, value in everything.items() if key != "target_probability"} == {
        key: value for key, value in plain.items() if key != "target_probability"
    }
