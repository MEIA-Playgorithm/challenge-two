from pathlib import Path

import pandas as pd
import pytest

from config import load_game_data_schema
from features.elo import add_elo
from features.game_features import build_features
from preparation.clean_data import prepare_games, prepare_team_games


def games() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "game_id": "a",
                "game_date": pd.Timestamp("2024-01-01"),
                "season_start": 2023,
                "home_team_id": "H",
                "away_team_id": "A",
                "home_win": 1.0,
            },
            {
                "game_id": "b",
                "game_date": pd.Timestamp("2024-01-01"),
                "season_start": 2023,
                "home_team_id": "H",
                "away_team_id": "B",
                "home_win": 0.0,
            },
            {
                "game_id": "c",
                "game_date": pd.Timestamp("2024-01-02"),
                "season_start": 2023,
                "home_team_id": "H",
                "away_team_id": "A",
                "home_win": 1.0,
            },
        ]
    )


def test_same_day_and_future_results_cannot_change_pregame_elo() -> None:
    frame = games()
    before = add_elo(frame)
    changed = frame.copy()
    changed.loc[0, "home_win"] = 0.0
    changed.loc[1, "home_win"] = 1.0
    changed.loc[2, "home_win"] = 0.0
    after = add_elo(changed)
    pd.testing.assert_frame_equal(
        before.iloc[:2][["diff_elo", "elo_probability"]], after.iloc[:2][["diff_elo", "elo_probability"]]
    )
    only_future = frame.copy()
    only_future.loc[2, "home_win"] = 0.0
    pd.testing.assert_frame_equal(
        before[["diff_elo", "elo_probability"]], add_elo(only_future)[["diff_elo", "elo_probability"]]
    )
    initial = 1 / (1 + 10 ** (-65 / 400))
    assert before.loc[0, "elo_probability"] == pytest.approx(initial)
    assert before.loc[2, "diff_elo"] == pytest.approx(20 * (2 - 3 * initial))


def test_season_regression_bubble_and_missing_fixture_outcomes() -> None:
    frame = games().iloc[[0]].copy()
    next_game = {
        **frame.iloc[0].to_dict(),
        "game_id": "next",
        "game_date": pd.Timestamp("2024-10-01"),
        "season_start": 2024,
        "home_win": float("nan"),
    }
    later = {**next_game, "game_id": "later", "game_date": pd.Timestamp("2024-10-02")}
    rated = add_elo(pd.concat([frame, pd.DataFrame([next_game, later])], ignore_index=True))
    initial = 1 / (1 + 10 ** (-65 / 400))
    assert rated.loc[1, "diff_elo"] == pytest.approx(0.75 * 40 * (1 - initial))
    assert rated.loc[2, "diff_elo"] == rated.loc[1, "diff_elo"]
    bubble = frame.assign(game_date=pd.Timestamp("2020-08-01"), season_start=2019)
    assert add_elo(bubble).elo_probability.iloc[0] == 0.5


def fixture_features(omit_first: bool = False) -> pd.DataFrame:
    root = Path(__file__).parents[1]
    schema = load_game_data_schema(root / "config.yaml")
    raw = root / "tests/fixtures/raw/kaggle_eoinamoore_historical_nba"
    game_rows = prepare_games(pd.read_csv(raw / "Games.csv", dtype=object).astype(schema.raw_games), schema)
    team_rows = prepare_team_games(
        pd.read_csv(raw / "TeamStatistics.csv", dtype=object).astype(schema.raw_team_statistics), schema
    )
    if omit_first:
        team_rows = team_rows[team_rows["game_id"] != game_rows.iloc[0]["game_id"]]
    return build_features(game_rows, team_rows, schema)


def test_preparation_feature_frame_contains_appended_elo_columns() -> None:
    features = fixture_features()
    assert list(features.columns)[-2:] == ["diff_elo", "elo_probability"]
    assert features["elo_probability"].between(0, 1).all()
    assert features["diff_elo"].notna().all()


def test_elo_keeps_results_even_without_team_statistics() -> None:
    base, reduced = fixture_features(), fixture_features(omit_first=True)
    shared = base.set_index("game_id").loc[reduced["game_id"]]
    assert reduced["diff_elo"].tolist() == pytest.approx(shared["diff_elo"].tolist())
    assert reduced["elo_probability"].tolist() == pytest.approx(shared["elo_probability"].tolist())
