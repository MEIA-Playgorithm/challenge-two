import shutil
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from conftest import FIXTURE_RAW, SCHEMA, TEST_DATABASE, FakeDecisionsClient, FakeMlClient, make_settings
from db import connect
from main import create_app


def test_tables_are_listed_from_the_schema_without_reading_files(tmp_path: Path) -> None:
    client = TestClient(create_app(make_settings(tmp_path / "no-data"), FakeMlClient(), FakeDecisionsClient()))

    processed = client.get("/data/processed").json()
    features = client.get("/data/features").json()

    assert [table["name"] for table in processed] == [
        "games",
        "team_games",
        "player_games",
        "schedule",
        "teams",
        "injury_reports",
    ]
    assert [table["name"] for table in features] == ["game_features", "player_features"]
    assert processed[0]["columns"][1] == {"name": "game_date", "dtype": "datetime64[ns]"}
    assert [c["name"] for c in features[0]["columns"]] == list(SCHEMA.features)
    player_columns = [c["name"] for c in features[1]["columns"]]
    assert player_columns[:5] == ["game_id", "player_id", "team_id", "game_date", "season_start"]
    assert player_columns[5:] == SCHEMA.player_feature_columns + SCHEMA.player_targets


def test_summary_counts_rows_and_missing_values(client: TestClient) -> None:
    body = client.get("/data/processed/games/summary").json()

    games = pd.read_csv(FIXTURE_RAW / SCHEMA.games_file)
    assert body["name"] == "games"
    assert body["row_count"] == len(games)
    assert [c["name"] for c in body["columns"]] == list(SCHEMA.games)
    assert body["columns"][0] == {"name": "game_id", "dtype": "str", "missing_count": 0, "missing_share": 0.0}


def test_rows_are_paged_newest_first_with_iso_dates_and_plain_numbers(client: TestClient) -> None:
    first = client.get("/data/processed/games/rows", params={"limit": 2, "offset": 0}).json()
    second = client.get("/data/processed/games/rows", params={"limit": 2, "offset": 2}).json()

    assert first["columns"] == list(SCHEMA.games)
    assert first["limit"] == 2
    assert len(first["rows"]) == 2
    everything = client.get("/data/processed/games/rows", params={"limit": 500, "offset": 0}).json()["rows"]
    assert everything == sorted(everything, key=lambda row: (row[1], -int(row[0])), reverse=True)
    assert everything[-1][:3] == ["0022100002", "2021-10-20", 2021]
    assert first["rows"] + second["rows"] == everything[:4]
    assert second["offset"] == 2


def test_box_scores_start_with_the_newest_season(client: TestClient) -> None:
    # The numbers of the games of 1946 and 1999 are larger than the number of a game of 2021.
    with connect(TEST_DATABASE) as conn:
        conn.execute("UPDATE team_games SET game_id = '0029900001' WHERE game_id = '0022100003'")
        conn.execute("UPDATE team_games SET game_id = '0024600001' WHERE game_id = '0022100004'")

    rows = client.get("/data/processed/team_games/rows", params={"limit": 500}).json()["rows"]

    game_ids = [row[0] for row in rows]
    assert game_ids[-4:] == ["0029900001", "0029900001", "0024600001", "0024600001"]
    assert game_ids[:-4] == sorted(game_ids[:-4], reverse=True)


def test_feature_rows_have_null_for_missing_values(client: TestClient) -> None:
    body = client.get("/data/features/game_features/rows", params={"limit": 500}).json()

    rows = [dict(zip(body["columns"], row, strict=True)) for row in body["rows"]]
    row = next(row for row in rows if row["game_id"] == "0022100001")
    assert row["game_date"] == "2021-10-20"
    assert row["diff_last5_win"] is None
    assert row["home_games_played"] == 0
    assert client.get("/data/features/game_features/summary").json()["row_count"] == body["total"]


def test_unknown_table_returns_404_and_a_table_of_the_other_group_too(client: TestClient) -> None:
    assert client.get("/data/processed/unknown/summary").status_code == 404
    assert client.get("/data/processed/game_features/rows").status_code == 404
    assert client.get("/data/features/games/summary").status_code == 404


def test_invalid_limit_returns_422(client: TestClient) -> None:
    assert client.get("/data/features/player_features/rows", params={"limit": 501}).status_code == 422


def test_empty_tables_have_no_rows(tmp_path: Path) -> None:
    client = TestClient(create_app(make_settings(tmp_path / "no-data"), FakeMlClient(), FakeDecisionsClient()))

    assert client.get("/data/processed/games/summary").json()["row_count"] == 0
    assert client.get("/data/features/game_features/rows").json()["rows"] == []


def test_preparation_returns_the_row_counts_of_the_11_tables(tmp_path: Path) -> None:
    client = TestClient(create_app(make_settings(FIXTURE_RAW), FakeMlClient(), FakeDecisionsClient()))

    response = client.post("/preparation")

    assert response.status_code == 200
    tables = {table["name"]: table["rows"] for table in response.json()["tables"]}
    assert list(tables) == [
        "games",
        "team_games",
        "player_games",
        "game_features",
        "player_features",
        "schedule",
        "teams",
        "injury_reports",
        "injury_audit",
        "play_chances",
        "play_rows",
    ]
    assert tables["games"] == len(pd.read_csv(FIXTURE_RAW / SCHEMA.games_file))
    assert client.get("/data/processed/games/summary").json()["row_count"] == tables["games"]
    assert client.get("/data/features/player_features/summary").json()["row_count"] == tables["player_features"]


def test_preparation_twice_gives_the_same_counts(client: TestClient) -> None:
    first = client.post("/preparation").json()
    second = client.post("/preparation").json()

    assert first == second


def test_a_failed_preparation_returns_422_and_can_run_again(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    shutil.copytree(FIXTURE_RAW, data_dir)
    team_statistics = data_dir / SCHEMA.team_statistics_file
    good = team_statistics.read_text(encoding="utf-8")
    team_statistics.write_text("broken", encoding="utf-8")
    client = TestClient(create_app(make_settings(data_dir), FakeMlClient(), FakeDecisionsClient()))

    assert client.post("/preparation").status_code == 422
    team_statistics.write_text(good, encoding="utf-8")

    assert client.post("/preparation").status_code == 200


def test_player_features_have_the_declared_columns(client: TestClient) -> None:
    declared = [c["name"] for c in client.get("/data/features").json()[1]["columns"]]

    body = client.get("/data/features/player_features/rows", params={"limit": 1}).json()

    assert body["columns"] == declared
    row = dict(zip(body["columns"], body["rows"][0], strict=True))
    assert isinstance(row["home"], int)
    assert isinstance(row["points"], float)
