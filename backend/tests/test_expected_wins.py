import math
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from ai.decision.request_cache import RequestCache
from ai.prediction.expected_wins import (
    exact_distribution,
    mean_and_deviation,
    percentile_interval,
    simulate_wins,
    simulated_distribution,
    wins_distribution,
)
from config import load_expected_wins_settings
from conftest import CONFIG_FILE, SCHEMA, copy_fixture_with_absences, fixture_config_text, make_settings, trained_client
from features.game_features import build_features, build_fixture_features
from features.opening_squads import SQUAD_TYPES
from test_game_data_preparation import league

TEAM = "1610612738"
GAME_OCT_23 = "0022300040"


def test_the_exact_distribution_sums_to_1() -> None:
    assert math.isclose(sum(exact_distribution([0.1, 0.5, 0.9, 0.33, 0.7])), 1.0)


def test_equal_chances_of_one_half_give_the_binomial_distribution() -> None:
    exact = exact_distribution([0.5] * 4)
    expected = [math.comb(4, wins) / 16 for wins in range(5)]
    assert np.allclose(exact, expected)


def test_chances_of_0_and_1_are_deterministic() -> None:
    exact = exact_distribution([1.0, 0.0, 1.0, 1.0])
    assert exact == [0.0, 0.0, 0.0, 1.0, 0.0]
    assert mean_and_deviation(exact) == (3.0, 0.0)


def test_a_big_margin_always_wins() -> None:
    wins = simulate_wins([500.0, -500.0, 500.0], 14.0, 4.0, 50, 1)
    assert set(wins.tolist()) == {2}
    assert percentile_interval(wins, 0.9) == (2, 2)


def test_the_mean_and_the_deviation_follow_the_chances() -> None:
    chances = [0.2, 0.5, 0.9]
    mean, deviation = mean_and_deviation(exact_distribution(chances))
    assert math.isclose(mean, sum(chances))
    assert math.isclose(deviation, math.sqrt(sum(p * (1 - p) for p in chances)))


MARGINS = [-7.0, 3.0, 11.0, 0.0, -2.0]


def test_the_simulation_repeats_with_a_seed_and_follows_the_exact_distribution() -> None:
    for shift in (0.0, 4.0):
        first = simulate_wins(MARGINS, 14.0, shift, 10000, 42)
        assert np.array_equal(first, simulate_wins(MARGINS, 14.0, shift, 10000, 42))
        simulated = simulated_distribution(first, len(MARGINS))
        exact = wins_distribution(MARGINS, 14.0, shift)
        assert max(abs(a - b) for a, b in zip(exact, simulated, strict=True)) < 0.02


def test_a_strength_shift_widens_the_spread_and_no_shift_means_independent_games() -> None:
    margins = [2.0] * 60
    independent = wins_distribution(margins, 14.0, 0.0)
    assert np.allclose(independent, exact_distribution([NormalDist(0, 14).cdf(2)] * 60))
    shifted = wins_distribution(margins, 14.0, 4.0)
    assert math.isclose(sum(shifted), 1.0)
    assert mean_and_deviation(shifted)[1] > 1.5 * mean_and_deviation(independent)[1]


def test_the_interval_holds_at_least_90_percent_of_the_runs() -> None:
    wins = simulate_wins([*MARGINS, 5.0, -12.0], 14.0, 4.0, 10000, 42)
    low, high = percentile_interval(wins, 0.9)
    assert low <= high
    assert ((wins >= low) & (wins <= high)).mean() >= 0.9


def make_client(tmp_path: Path) -> TestClient:
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text())
    return trained_client(make_settings(copy_fixture_with_absences(tmp_path), config))


def test_the_expected_wins_route(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    season = client.get(f"/season/{TEAM}/games").json()["games"]
    first = next(i for i, game in enumerate(season) if game["game_id"] == GAME_OCT_23)
    real_wins = [game["team_score"] > game["opponent_score"] for game in season]
    response = client.get(f"/season/{TEAM}/games/{GAME_OCT_23}/expected-wins")
    assert response.status_code == 200
    body = response.json()
    assert body["games_played"] == first
    assert body["games_left"] == len(season) - first
    assert body["wins_so_far"] == sum(real_wins[:first])
    assert "actual_final_wins" not in body
    assert body["sigma"] == load_expected_wins_settings(CONFIG_FILE).strength_shift
    assert body["target_probability"] is None
    assert [game["game_id"] for game in body["games"]] == [game["game_id"] for game in season[first:]]
    # The shift moves no win chance, so the mean is the sum of the chances. The 41 parts of the shift round it a little.
    chances = [game["win_chance"] for game in body["games"]]
    assert abs(body["mean"] - body["wins_so_far"] - sum(chances)) < 0.001 * len(chances)
    assert math.isclose(sum(item["exact"] for item in body["distribution"]), 1.0)
    assert math.isclose(sum(item["simulated"] for item in body["distribution"]), 1.0)
    assert [item["wins"] for item in body["distribution"]] == list(
        range(body["wins_so_far"], body["wins_so_far"] + body["games_left"] + 1)
    )
    assert body["interval"]["low"] <= body["mean"] <= body["interval"]["high"]
    assert body["max_difference"] < 0.02
    assert (body["simulations"], body["seed"]) == (10000, 42)
    assert client.get(f"/season/{TEAM}/games/{GAME_OCT_23}/expected-wins").json() == body


def test_a_preparation_clears_the_kept_answers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = make_client(tmp_path)
    path = f"/season/{TEAM}/games/{GAME_OCT_23}/expected-wins"
    cleared = []
    clear = RequestCache.clear
    monkeypatch.setattr(RequestCache, "clear", lambda cache: cleared.append(cache) or clear(cache))
    client.get(path)

    assert client.post("/preparation").status_code == 200

    # The expected wins, the prediction errors, the plans without a player and the goals each keep their answers. The
    # trades, the rest nights and the players keep 2 kinds.
    assert len(cleared) == 10
    assert all(not cache._results for cache in cleared)
    assert client.get(path).status_code == 200


def test_the_expected_wins_route_errors(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    assert client.get(f"/season/{TEAM}/games/missing/expected-wins").status_code == 404
    assert client.get("/season/1610612740/games/0022300033/expected-wins").status_code == 404


def test_the_expected_wins_at_the_first_and_the_last_game(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    season = client.get(f"/season/{TEAM}/games").json()["games"]
    real_wins = [game["team_score"] > game["opponent_score"] for game in season]

    first = client.get(f"/season/{TEAM}/games/{season[0]['game_id']}/expected-wins").json()
    assert (first["games_played"], first["wins_so_far"], first["games_left"]) == (0, 0, len(season))
    assert "actual_final_wins" not in first

    last = client.get(f"/season/{TEAM}/games/{season[-1]['game_id']}/expected-wins").json()
    assert (last["games_played"], last["games_left"]) == (len(season) - 1, 1)
    assert last["wins_so_far"] == sum(real_wins[:-1])
    assert [item["wins"] for item in last["distribution"]] == [last["wins_so_far"], last["wins_so_far"] + 1]
    chance = last["games"][0]["win_chance"]
    assert abs(last["distribution"][1]["exact"] - chance) < 0.001
    assert math.isclose(last["mean"], last["wins_so_far"] + last["distribution"][1]["exact"])


def opener_league(last_result: tuple[int, int]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Teams 1 and 3 play the opener of season 2022 on 20 October. Each played an earlier game in season 2021."""
    return league(
        ("2022-04-10", "1", "2", 110, 100),
        ("2022-04-12", "3", "4", 100, 90),
        ("2022-10-20", "1", "3", *last_result),
    )


def fixture_features(prepared: pd.DataFrame, team_games: pd.DataFrame) -> pd.DataFrame:
    opener = prepared.sort_values("game_date").iloc[[-1]]
    history = prepared[prepared["game_date"] < opener["game_date"].iloc[0]]
    schedule = prepared[prepared["season_start"] == 2022]
    columns = ["game_id", "game_date", "season_start", "home_team_id", "away_team_id"]
    no_players = pd.DataFrame(columns=list(SCHEMA.player_games))
    no_reports = pd.DataFrame(columns=list(SCHEMA.injury_reports))
    no_chances = pd.DataFrame(columns=["game_id", "team_id", "player_id", "chance"])
    return build_fixture_features(
        history,
        team_games,
        opener[columns],
        schedule,
        SCHEMA,
        no_players,
        no_reports,
        no_chances,
        pd.DataFrame(columns=list(SQUAD_TYPES)),
        {"points": 1.0},
    )


def test_a_season_opener_fixture_has_the_rest_days_of_training() -> None:
    prepared, team_games = opener_league((100, 98))
    training = build_features(prepared, team_games, SCHEMA).sort_values("game_date").iloc[-1]
    fixture = fixture_features(prepared, team_games).iloc[0]
    for column in ("home_rest_days", "away_rest_days", "home_back_to_back", "away_back_to_back"):
        assert fixture[column] == training[column]
    # The last game of each team was more than 14 days before: the cap.
    assert fixture["home_rest_days"] == 14
    assert fixture["away_rest_days"] == 14


def test_the_fixture_features_do_not_read_a_result_on_or_after_the_fixture() -> None:
    prepared, team_games = opener_league((100, 98))
    changed, changed_team_games = opener_league((60, 120))
    before = fixture_features(prepared, team_games).drop(columns=["home_win"])
    after = fixture_features(changed, changed_team_games).drop(columns=["home_win"])
    pd.testing.assert_frame_equal(before, after)
