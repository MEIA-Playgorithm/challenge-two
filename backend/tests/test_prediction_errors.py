from datetime import date
from math import log
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from ai.prediction.box_score_service import box_score_line
from ai.prediction.prediction import (
    BoxScoreLine,
    GameBoxScore,
    GamePlayer,
    GamePlayers,
    PlayerPrediction,
    StatErrors,
)
from ai.prediction.prediction_error_service import (
    availability_counts,
    brier,
    is_correct,
    log_loss,
    stat_errors,
)
from conftest import SCHEMA, copy_fixture_with_absences, fixture_config_text, make_settings, trained_client

TEAM = "1610612738"
LAST_GAME = "0022300048"


def player(player_id: str, availability: float, prediction: PlayerPrediction | None) -> GamePlayer:
    return GamePlayer(
        player_id=player_id,
        name=player_id,
        position="G",
        age=None,
        minutes=None,
        points=None,
        rebounds=None,
        assists=None,
        fatigue=0.0,
        days_since_last_game=None,
        form=0.0,
        status=None,
        status_reason=None,
        cutoff=date(2023, 12, 31),
        missed_games=0,
        availability=availability,
        prediction=prediction,
        spread=None,
        minutes_prediction=None,
        ranges=None,
        value_per_minute=None,
        role=None,
    )


def line(
    player_id: str, played: bool, points: float = 0.0, rebounds: float = 0.0, assists: float = 0.0
) -> BoxScoreLine:
    return BoxScoreLine(player_id, player_id, played, 30.0 if played else 0.0, points, rebounds, assists)


def players_of(*items: GamePlayer) -> GamePlayers:
    return GamePlayers("g", TEAM, date(2024, 1, 1), "ridge", {}, None, list(items))


def test_log_loss_brier_and_correct_on_hand_data() -> None:
    assert log_loss(0.8, won=True) == pytest.approx(-log(0.8))
    assert log_loss(0.8, won=False) == pytest.approx(-log(0.2))
    assert brier(0.8, won=True) == pytest.approx(0.04)
    assert brier(0.8, won=False) == pytest.approx(0.64)
    assert is_correct(0.5, won=True)
    assert not is_correct(0.5, won=False)
    assert is_correct(0.3, won=False)
    assert not is_correct(0.3, won=True)


def test_log_loss_is_clipped_at_zero_and_one() -> None:
    assert log_loss(0.0, won=True) == pytest.approx(-log(1e-15))
    assert log_loss(1.0, won=False) == pytest.approx(-log(1e-15), rel=1e-3)
    assert log_loss(1.0, won=True) == pytest.approx(1e-15, abs=1e-12)
    assert log_loss(0.0, won=False) == pytest.approx(0.0, abs=1e-12)


def test_stat_errors_are_a_mean_and_skip_a_player_who_did_not_play_and_a_player_without_a_prediction() -> None:
    players = players_of(
        player("a", 0.9, PlayerPrediction(20.0, 5.0, 4.0, "model")),
        player("b", 0.9, PlayerPrediction(10.0, 3.0, 2.0, "average")),
        player("c", 0.9, None),
        player("d", 0.2, PlayerPrediction(8.0, 2.0, 1.0, "model")),
    )
    box = GameBoxScore(
        "g",
        TEAM,
        [
            line("a", True, 25.0, 4.0, 4.0),
            line("b", True, 6.0, 3.0, 5.0),
            line("c", True, 9.0, 9.0, 9.0),
            line("d", False),
        ],
    )

    errors = stat_errors(players, box)

    # The players a and b count. The errors are 5 and 4 points, 1 and 0 rebounds, 0 and 3 assists.
    assert (errors.points, errors.rebounds, errors.assists, errors.players) == (4.5, 0.5, 1.5, 2)
    assert stat_errors(players, GameBoxScore("g", TEAM, [line("d", False)])) == StatErrors(0.0, 0.0, 0.0, 0)


def test_availability_hits_and_the_always_plays_baseline() -> None:
    players = players_of(player("a", 0.9, None), player("b", 0.5, None), player("c", 0.2, None), player("d", 0.1, None))
    box = GameBoxScore(
        "g", TEAM, [line("a", True), line("b", False), line("c", False), line("d", True), line("e", True)]
    )

    counts = availability_counts(players, box)

    # a hit, b miss (expected to play), c hit, d miss. The player e played and was not listed: a miss.
    assert (counts.hits, counts.total, counts.played) == (2, 5, 3)


def test_the_route_gives_one_row_for_each_game_in_date_order(tmp_path: Path) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text())
    client = trained_client(make_settings(copy_fixture_with_absences(tmp_path), config))

    games = client.get(f"/season/{TEAM}/games").json()["games"]
    response = client.get(f"/season/{TEAM}/prediction-errors")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["team_id"] == TEAM
    assert body["game_result_algorithm"] == "linear_regression"
    assert body["player_algorithm"] == "two_stage_ridge"
    rows = body["games"]
    assert [row["game_id"] for row in rows] == [game["game_id"] for game in games]
    assert [row["date"] for row in rows] == sorted(row["date"] for row in rows)
    for row, game in zip(rows, games, strict=True):
        assert row["opponent_id"] == game["opponent_id"]
        assert row["home"] == game["home"]
        assert 0.0 <= row["win_chance"] <= 1.0
        assert row["won"] == (game["team_score"] > game["opponent_score"])
        assert row["correct"] == ((row["win_chance"] >= 0.5) == row["won"])
        assert row["log_loss"] >= 0.0
        assert row["brier"] == pytest.approx((row["win_chance"] - row["won"]) ** 2)
        assert set(row["stats"]) == {"points", "rebounds", "assists", "players"}
        assert row["stats"]["players"] >= 0
        assert min(row["stats"]["points"], row["stats"]["rebounds"], row["stats"]["assists"]) >= 0.0
        assert set(row["availability"]) == {"hits", "total", "played"}
        assert row["availability"]["hits"] <= row["availability"]["total"]

    assert client.get(f"/season/{TEAM}/prediction-errors").json() == body
    assert client.get("/season/1/prediction-errors").status_code == 404


def test_a_listed_player_who_is_not_in_the_box_score_did_not_play() -> None:
    players = players_of(player("a", 0.9, None), player("dnp", 0.9, None))
    box = GameBoxScore("g", TEAM, [line("a", True)])

    counts = availability_counts(players, box)

    # a is a hit. dnp is expected to play and has no line, so he did not play: a miss.
    assert (counts.hits, counts.total, counts.played) == (1, 2, 1)


def test_a_player_who_played_and_was_not_listed_counts_as_a_miss() -> None:
    players = players_of(player("a", 0.9, None))
    box = GameBoxScore("g", TEAM, [line("a", True), line("x", True), line("y", False)])

    counts = availability_counts(players, box)

    # a is a hit. x played and was not listed: a miss. y did not play and was not listed: not rated.
    assert (counts.hits, counts.total, counts.played) == (1, 2, 2)


def season_client_with(tmp_path: Path, *, change_result: bool) -> TestClient:
    """Build the fixture app for the last season 2023. Optionally change the real result of one game."""
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text())
    data_dir = copy_fixture_with_absences(tmp_path)
    if change_result:
        games_path = data_dir / SCHEMA.games_file
        games = pd.read_csv(games_path, dtype=str, keep_default_na=False)
        last = games["gameId"] == LAST_GAME
        games.loc[last, ["homeScore", "awayScore", "winner"]] = ["150", "60", TEAM]
        games.to_csv(games_path, index=False)
        team_path = data_dir / SCHEMA.team_statistics_file
        teams = pd.read_csv(team_path, dtype=str, keep_default_na=False)
        in_game = teams["gameId"] == LAST_GAME
        teams.loc[in_game, "teamScore"] = teams.loc[in_game, "teamId"].map({TEAM: "150"}).fillna("60")
        teams.to_csv(team_path, index=False)
        statistics_path = data_dir / SCHEMA.player_statistics_file
        statistics = pd.read_csv(statistics_path, dtype=str, keep_default_na=False)
        own = statistics["gameId"] == LAST_GAME
        statistics.loc[own, ["points", "assists", "reboundsTotal"]] = "40"
        statistics.to_csv(statistics_path, index=False)
    return trained_client(make_settings(data_dir, config))


def test_a_changed_result_does_not_change_the_predictions_of_that_game(tmp_path: Path) -> None:
    original = tmp_path / "original"
    changed = tmp_path / "changed"
    original.mkdir()
    changed.mkdir()
    before = season_client_with(original, change_result=False)
    after = season_client_with(changed, change_result=True)

    chance_before = before.get(f"/season/{TEAM}/win-chance/{LAST_GAME}").json()["win_probability"]
    chance_after = after.get(f"/season/{TEAM}/win-chance/{LAST_GAME}").json()["win_probability"]
    players_before = before.get(f"/season/{TEAM}/games/{LAST_GAME}/players").json()["players"]
    players_after = after.get(f"/season/{TEAM}/games/{LAST_GAME}/players").json()["players"]
    box_after = after.get(f"/season/{TEAM}/games/{LAST_GAME}/box-score").json()["players"]

    assert chance_after == chance_before
    assert [p["prediction"] for p in players_after] == [p["prediction"] for p in players_before]
    assert any(line["points"] == 40.0 for line in box_after)


def test_the_box_score_line_holds_every_stat_and_0_for_a_player_who_sat() -> None:
    stats = dict.fromkeys(("steals", "blocks", "turnovers", "field_goals_made", "field_goals_attempted"), 3.0)
    shots = dict.fromkeys(
        (
            "three_pointers_made",
            "three_pointers_attempted",
            "free_throws_made",
            "free_throws_attempted",
            "points",
            "rebounds_total",
            "assists",
        ),
        2.0,
    )
    row = {"player_id": "1", "minutes": 20.04, "plus_minus": -7.0, **stats, **shots}

    line = box_score_line(row, {"1": "One"})
    sat = box_score_line({**row, "minutes": 0.0}, {})

    assert (line.name, line.minutes, line.steals, line.three_pointers_made, line.plus_minus) == ("One", 20.0, 3, 2, -7)
    assert (sat.played, sat.steals, sat.plus_minus) == (False, 0.0, 0.0)
