"""The inputs from the team mates of tonight and from the opponent. The table and the page of a game give the same row."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ai.prediction.player_predictor import PlayerPredictor
from ai.prediction.player_reader import PlayerReader
from ai.training.fitting import fit, input_pushes, predict
from ai.training.two_stages import TWO_STAGES, statistics_inputs
from config import DataViewSettings
from conftest import (
    SCHEMA,
    TEST_DATABASE,
    FakeMlClient,
    copy_fixture_with_absences,
    fixture_config_text,
    make_settings,
    prepared_client,
)
from db import connect, read_frame
from features.expected_rotation import (
    ANY_POSITION,
    ROTATION_COLUMNS,
    GameBefore,
    PastGame,
    PlayerForm,
    TeamMate,
    past_game,
    points_allowed,
    position_shares,
    rotation_inputs,
)
from features.player_features import build_player_features, player_feature_dtypes
from preparation.raw_data_repository import RawDataRepository
from preparation.raw_data_service import RawDataService

DAY = pd.Timestamp.fromisoformat("2024-01-10")
FORM = PlayerForm(minutes=20.0, shots_rate=0.4, points_rate=0.5)


def game_with(*mates: TeamMate, back_to_back: bool = False, factor: float = 1.0) -> GameBefore:
    return GameBefore(DAY, "t", 1, list(mates), back_to_back, factor)


def star(status: str | None = None, *games: str) -> TeamMate:
    played = {(game, "t") for game in games}
    return TeamMate("star", 36.0, status, 0, usual_shots=50.0, start_share=1.0, played=played)


# The star missed the games c and d, and the player started them and played more.
GAMES = [
    PastGame("a", "t", 18.0, started=False, free_throws=1.0),
    PastGame("b", "t", 18.0, started=False, free_throws=1.0),
    PastGame("c", "t", 32.0, started=True, free_throws=4.0),
    PastGame("d", "t", 32.0, started=True, free_throws=4.0),
]


def test_the_games_with_the_same_team_mates_count_the_most() -> None:
    plays = rotation_inputs("me", ANY_POSITION, GAMES, FORM, game_with(star("Available", "a", "b")))
    out = rotation_inputs("me", ANY_POSITION, GAMES, FORM, game_with(star("Out", "a", "b")))

    assert plays["similar_minutes"] < 21
    assert out["similar_minutes"] > 29
    # The place of a starter is free, and so are his shots and his minutes at the same position.
    assert out["bench_gap"] > plays["bench_gap"]
    assert out["same_position_gap"] > 1 > plays["same_position_gap"]
    assert out["shots_rate"] > 0
    assert (plays["last_start"], plays["team_minutes"]) == (1.0, out["team_minutes"])


@pytest.mark.parametrize(
    ("season", "minutes", "position", "started"),
    [(2023, 10.0, "G", True), (2023, 40.0, None, False), (2023, 40.0, "", False), (2021, 30.0, None, True)],
)
def test_a_season_with_no_starters_in_the_box_scores_uses_the_minutes(
    season: int, minutes: float, position: str | None, *, started: bool
) -> None:
    row = {"game_id": "a", "team_id": "t", "season_start": season, "minutes": minutes}
    assert past_game({**row, "starting_position": position, "free_throws_attempted": np.nan}).started == started


def test_a_player_with_no_game_for_the_team_keeps_his_usual_minutes() -> None:
    games = [replace(game, team_id="old") for game in GAMES]
    row = rotation_inputs("me", ANY_POSITION, games, FORM, game_with(star(None, "a"), back_to_back=True, factor=1.1))

    assert (row["similar_minutes"], row["team_minutes"], row["back_to_back_minutes"]) == (20.0, 20.0, 20.0)
    assert (row["bench_gap"], row["same_position_gap"], row["shots_rate"]) == (0.0, 1.0, 0.0)
    assert row["opponent_rate"] == pytest.approx(0.05)
    assert list(row) == ROTATION_COLUMNS


def test_the_chance_to_play_comes_from_the_classifier_and_then_from_the_rule() -> None:
    assert TeamMate("a", 30.0, "Out", 0, chance=0.9).play_chance() == 0.0
    assert TeamMate("a", 30.0, "Questionable", 0, chance=0.4).play_chance() == 0.4
    assert TeamMate("a", 30.0, None, 0).play_chance() > 0.9
    assert TeamMate("a", 30.0, "Doubtful", 0).play_chance() < 0.1
    assert TeamMate("a", 30.0, "Doubtful", 0, joined=True).play_chance() > 0.9


def test_the_position_is_the_share_of_the_flags() -> None:
    flags = {"personId": ["a", "b"], "guard": [1.0, np.nan], "forward": [1.0, 0.0], "center": [0.0, 0.0]}
    assert position_shares(pd.DataFrame(flags)) == {"a": (0.5, 0.5, 0.0), "b": ANY_POSITION}


def test_a_team_that_allows_many_points_has_a_factor_above_1() -> None:
    days = pd.date_range("2024-01-01", periods=10)
    games = pd.DataFrame(
        {
            "game_id": [str(day) for day in range(10)],
            "game_date": days,
            "season_start": 2023,
            "home_team_id": ["soft", "other"] * 5,
            "away_team_id": ["good", "good"] * 5,
            "home_score": 100.0,
            # The team "good" scores 130 points against "soft" and 100 against "other".
            "away_score": [130.0, 100.0] * 5,
        }
    )
    allowed = points_allowed(games)

    assert allowed.factor("soft", 2023) > 1.05
    assert allowed.factor("other", 2023) < 1
    assert allowed.factor("new", 2023) == 1.0


@pytest.fixture
def prepared(tmp_path: Path) -> Path:
    """Fill the tables with the fixture games. Return the data folder."""
    data_dir = copy_fixture_with_absences(tmp_path)
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text())
    prepared_client(make_settings(data_dir, config))
    return data_dir


def test_the_page_of_a_game_gives_the_rows_of_the_table(prepared: Path) -> None:
    raw_data = RawDataService(SCHEMA, RawDataRepository(prepared))
    predictor = PlayerPredictor(SCHEMA, FakeMlClient())
    compared = 0
    for season in (2021, 2022, 2023):
        reader = PlayerReader(SCHEMA, DataViewSettings(season), TEST_DATABASE, raw_data)
        with connect(TEST_DATABASE) as conn:
            query = "SELECT * FROM player_features WHERE season_start = %s"
            table = read_frame(conn, query, (season,), player_feature_dtypes(SCHEMA))
        for game_id, team_id in table[["game_id", "team_id"]].drop_duplicates().to_numpy().tolist():
            stored = table[(table["game_id"] == game_id) & (table["team_id"] == team_id)]
            rows = predictor.rows(reader.roster(team_id, game_id))
            players = [player for player in stored["player_id"] if player in rows.index]
            expected = stored.set_index("player_id").loc[players, SCHEMA.player_feature_columns]
            np.testing.assert_allclose(
                rows.loc[players, SCHEMA.player_feature_columns].to_numpy(float), expected.to_numpy(float), atol=1e-9
            )
            compared += len(players)
    assert compared > 0


def test_a_result_never_changes_the_row_of_its_own_day_or_of_an_earlier_one(prepared: Path) -> None:
    del prepared
    with connect(TEST_DATABASE) as conn:
        games = read_frame(conn, "SELECT * FROM games", (), SCHEMA.games)
        players = read_frame(conn, "SELECT * FROM player_games", (), SCHEMA.player_games)
        reports = read_frame(conn, "SELECT * FROM injury_reports", (), SCHEMA.injury_reports)
    before = build_player_features(players, games, reports, SCHEMA)
    day = before["game_date"].max()
    today = games.loc[games["game_date"] >= day, "game_id"]
    changed_games, changed_players = games.copy(), players.copy()
    changed_games.loc[games["game_date"] >= day, ["home_score", "away_score"]] = 999.0
    of_day = players["game_id"].isin(today) & (players["minutes"] > 0)
    changed_players.loc[of_day, ["points", "minutes", "field_goals_attempted", "free_throws_attempted"]] = 99.0
    changed_players.loc[of_day, "starting_position"] = "C"

    after = build_player_features(changed_players, changed_games, reports, SCHEMA)

    assert (before["game_date"] == day).any()
    pd.testing.assert_frame_equal(before[SCHEMA.player_feature_columns], after[SCHEMA.player_feature_columns])


def test_the_statistics_read_the_predicted_minutes_and_not_the_real_ones() -> None:
    rows = pd.DataFrame(
        {
            "points_decay12": [10.0, 5.0],
            "minutes_decay12": [20.0, 0.5],
            "similar_minutes": [25.0, 1.0],
            "opponent_rate": [0.1, 0.0],
            "points": [30.0, 0.0],
            "minutes": [40.0, 1.0],
        }
    )
    features = ["points_decay12", "minutes_decay12", "similar_minutes", "opponent_rate"]
    inputs = statistics_inputs(rows[features], np.array([30.0, -1.0]))

    # The minutes inputs act only through the predicted minutes, and nobody plays less than 0 minutes.
    assert "similar_minutes" not in inputs
    assert "opponent_rate" not in inputs
    assert inputs["predicted_minutes"].tolist() == [30.0, 0.0]
    assert inputs["minutes_x_points_decay12_rate"].tolist() == [15.0, 0.0]
    assert inputs["minutes_x_opponent_rate"].tolist() == [3.0, 0.0]

    ml = FakeMlClient()
    model = fit(ml, TWO_STAGES, features, ["points", "minutes"], rows)
    assert [request["targets"] for request in ml.trained] == [["minutes"], ["points"]]
    # The fake service gives the usual minutes.
    place = model["statistics_model"]["features"].index("predicted_minutes")
    assert [row[place] for row in ml.trained[1]["inputs"]] == [20.0, 0.5]
    ml.predictors["points"] = lambda lines: [[2 * line["predicted_minutes"]] for line in lines]
    assert predict(ml, model, rows).tolist() == [[40.0, 20.0], [1.0, 0.5]]
    spread = rows["minutes_decay12"].std()
    assert input_pushes(ml, model, rows)[:, 1].tolist() == pytest.approx([2 * spread, spread])
