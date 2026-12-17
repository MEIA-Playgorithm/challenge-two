"""The injury reports, the schedule and the teams: the cleaning, the season routes and the list of players of a game."""

import shutil
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from ai.prediction.game_players_service import first_last_name
from conftest import (
    FIXTURE_RAW,
    SCHEMA,
    FakeMlClient,
    fixture_config_text,
    make_settings,
    prepared_client,
    train_default_models,
    trained_client,
)
from preparation.clean_data import (
    injury_audit,
    injury_file_counts,
    last_injury_reports,
    prepare_injury_reports,
    prepare_schedule,
    prepare_teams,
)

TEAM = "1610612738"
OTHER_TEAM = "1610612740"
PLAYED_GAME = "0022300048"
FUTURE_GAME = "0022300049"
RAW_COLUMNS = list(SCHEMA.raw_injury_reports)


def report_row(report_time: str, person_id: str | None, status: str | None, **changes: str | None) -> dict:
    row = {
        "game_id": "0022300048",
        "game_date": "2023-11-02",
        "report_datetime": report_time,
        "team_id": TEAM,
        "person_id": person_id,
        "report_player_name": "Name",
        "current_status": status,
        "reason": "Injury",
    }
    return {**row, **changes}


def last_reports(*rows: dict) -> pd.DataFrame:
    raw = pd.DataFrame(rows, columns=RAW_COLUMNS)
    return last_injury_reports(prepare_injury_reports(raw, SCHEMA), SCHEMA)


def test_a_report_at_23_59_the_day_before_counts_and_one_at_midnight_of_the_game_day_does_not() -> None:
    reports = last_reports(
        report_row("2023-11-01T23:59:00.000000", "1", "Out"),
        report_row("2023-11-02T00:00:00.000000", "1", "Available"),
        report_row("2023-11-02T00:00:01.000000", "2", "Out"),
    )

    assert reports["person_id"].tolist() == ["1"]
    assert reports["status"].tolist() == ["Out"]
    assert reports["report_time"].tolist() == [pd.Timestamp("2023-11-01 23:59:00")]


def test_the_latest_report_before_the_game_wins_and_a_player_missing_from_it_is_not_listed() -> None:
    reports = last_reports(
        report_row("2023-11-01T10:00:00.000000", "1", "Out"),
        report_row("2023-11-01T10:00:00.000000", "2", "Out"),
        report_row("2023-11-01T18:00:00.000000", "1", "Questionable"),
        report_row("2023-11-01T18:00:00.000000", "1", "Probable"),
        report_row("2023-11-01T12:00:00.000000", "9", "Out", team_id=OTHER_TEAM),
    )

    mine = reports[reports["team_id"] == TEAM]
    assert mine["person_id"].tolist() == ["1"]
    # Two rows of one player in the last report: the later row wins.
    assert mine["status"].tolist() == ["Probable"]
    # The last report is chosen for each team.
    assert reports[reports["team_id"] == OTHER_TEAM]["person_id"].tolist() == ["9"]


def test_a_row_with_no_player_id_no_status_or_no_regular_season_game_is_dropped() -> None:
    reports = last_reports(
        report_row("2023-11-01T10:00:00.000000", "1", "Out"),
        report_row("2023-11-01T10:00:00.000000", None, "Out"),
        report_row("2023-11-01T10:00:00.000000", "2", None, reason="NOT YET SUBMITTED"),
        report_row("2023-11-01T10:00:00.000000", "3", "Out", game_id="0042300101"),
        report_row("2023-11-01T10:00:00.000000", "4", "Out", game_id=None),
    )

    assert reports["person_id"].tolist() == ["1"]


def test_the_last_report_is_chosen_before_the_rows_with_no_player_id_are_dropped() -> None:
    reports = last_reports(
        report_row("2023-11-01T10:00:00.000000", "1", "Out"),
        report_row("2023-11-01T20:00:00.000000", None, "Out"),
        report_row("2023-11-01T20:00:00.000000", "2", "Questionable"),
    )

    # The report of 20:00 is the last one. Its row with no player id is dropped, and player 1 is not in it.
    assert reports["person_id"].tolist() == ["2"]


def test_a_last_report_with_only_rows_with_no_player_id_leaves_no_player() -> None:
    reports = last_reports(
        report_row("2023-11-01T10:00:00.000000", "1", "Out"),
        report_row("2023-11-01T20:00:00.000000", None, "Out"),
    )

    assert reports.empty


def test_an_unusable_later_report_does_not_hide_the_players_of_an_earlier_report() -> None:
    reports = last_reports(
        report_row("2023-11-01T10:00:00.000000", "1", "Out"),
        report_row("2023-11-01T20:00:00.000000", None, None, reason="NOT YET SUBMITTED"),
    )

    assert reports["person_id"].tolist() == ["1"]


def test_the_audit_counts_the_rows_of_each_file_and_the_games_of_the_table() -> None:
    raw = pd.DataFrame(
        [
            report_row("2023-11-01T10:00:00.000000", "1", "Out"),
            report_row("2023-11-01T10:00:00.000000", None, "Out"),
            report_row("2023-11-01T10:00:00.000000", None, None, report_player_name=None),
        ],
        columns=RAW_COLUMNS,
    )
    reports = last_injury_reports(prepare_injury_reports(raw, SCHEMA), SCHEMA)

    audit = injury_audit([injury_file_counts(2023, raw), injury_file_counts(2022, raw.iloc[:0])], reports, SCHEMA)

    assert audit.to_dict("records") == [
        {"season": 2023, "rows": 3, "player_rows": 2, "matched_ids": 1, "games_with_report": 1},
        {"season": 2022, "rows": 0, "player_rows": 0, "matched_ids": 0, "games_with_report": 0},
    ]


def test_the_schedule_keeps_regular_season_games_with_the_date_and_the_tip() -> None:
    raw = pd.DataFrame(
        {
            "gameId": ["22500001", "12500001", "42500101", "22500001", "22500002"],
            "gameDateTimeEst": [
                "2025-10-21 19:30:00",
                "2025-10-01 19:00:00",
                "2026-04-20 20:30:00",
                "2025-10-21 19:30:00",
                "2025-10-22 00:00:00",
            ],
            "homeTeamId": ["1", "1", "1", "1", "2"],
            "awayTeamId": ["2", "2", "2", "2", "1"],
        }
    )

    schedule = prepare_schedule([raw], SCHEMA)

    assert schedule.to_dict("records") == [
        {
            "game_id": "0022500001",
            "game_date": pd.Timestamp("2025-10-21"),
            "season_start": 2025,
            "tip": "19:30",
            "home_team_id": "1",
            "away_team_id": "2",
        },
        {
            "game_id": "0022500002",
            "game_date": pd.Timestamp("2025-10-22"),
            "season_start": 2025,
            "tip": "00:00",
            "home_team_id": "2",
            "away_team_id": "1",
        },
    ]


def test_the_teams_table_has_the_current_name_of_each_franchise_without_spaces_in_the_abbreviation() -> None:
    raw = pd.DataFrame(
        {
            "teamId": ["1", "1", "2"],
            "teamCity": ["Old", "Atlanta", "Boston"],
            "teamName": ["Hawks", "Hawks", "Celtics"],
            "teamAbbrev": ["OLD  ", "ATL  ", "BOS"],
            "seasonActiveTill": [1954, 2999, 2999],
        }
    )

    teams = prepare_teams(raw, SCHEMA)

    assert teams.to_dict("records") == [
        {"team_id": "1", "city": "Atlanta", "name": "Hawks", "abbr": "ATL"},
        {"team_id": "2", "city": "Boston", "name": "Celtics", "abbr": "BOS"},
    ]


def make_client(tmp_path: Path, data_dir: Path = FIXTURE_RAW) -> TestClient:
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text())
    return trained_client(make_settings(data_dir, config))


def test_the_games_route_has_the_abbreviations_and_the_tip_of_each_game(tmp_path: Path) -> None:
    body = make_client(tmp_path).get(f"/season/{TEAM}/games").json()

    assert body["teams"][TEAM]["abbr"] == "BOS"
    assert body["teams"][OTHER_TEAM]["abbr"] == "NOP"
    assert {game["game_id"]: game["tip"] for game in body["games"]}[PLAYED_GAME] == "19:00"
    assert all(game["tip"] == "19:00" for game in body["games"])
    # The played games only: the schedule games that have no result are not in the answer.
    assert FUTURE_GAME not in [game["game_id"] for game in body["games"]]


def test_the_injury_audit_route_reads_the_counts_of_the_preparation(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    audit = client.get("/data/injury-audit").json()

    # The seasons 2019 to 2023 (the last season of the test config) have a file each. Only the file of the season 2023 has rows.
    assert [row["season"] for row in audit] == list(range(2019, 2024))
    assert {row["season"]: row for row in audit}[2023] == {
        "season": 2023,
        "rows": 14,
        "player_rows": 13,
        "matched_ids": 12,
        "games_with_report": 2,
    }
    assert all(row["rows"] == 0 for row in audit if row["season"] != 2023)


def players_of(client: TestClient, game_id: str, team_id: str = TEAM) -> dict:
    response = client.get(f"/season/{team_id}/games/{game_id}/players")
    assert response.status_code == 200, response.text
    return response.json()


def test_the_players_route_has_the_status_the_reason_and_the_report_time(tmp_path: Path) -> None:
    body = players_of(make_client(tmp_path), PLAYED_GAME)

    by_id = {player["player_id"]: player for player in body["players"]}
    assert body["report_time"] == "2023-11-01T23:59:00"
    assert (by_id["380"]["status"], by_id["380"]["status_reason"]) == ("Out", "Injury: Knee")
    assert (by_id["382"]["status"], by_id["382"]["status_reason"]) == ("Probable", "Illness")
    # A player of the report who has no earlier game is listed, with the name of the report.
    assert by_id["999"]["name"] == "Unknown Rookie"
    assert (by_id["999"]["status"], by_id["999"]["status_reason"]) == ("Doubtful", None)
    # Not in the last report before the game: the earlier report and the report on the day of the game do not count.
    assert (by_id["381"]["status"], by_id["381"]["status_reason"]) == (None, None)
    assert by_id["383"]["status"] is None
    # An Out player stays in the list, with his chance to play.
    assert 0.0 <= by_id["380"]["availability"] <= 1.0
    # The other team has no usable report.
    assert players_of(make_client(tmp_path), PLAYED_GAME, OTHER_TEAM)["report_time"] is None


def test_a_game_that_is_not_played_yet_has_a_player_list_from_the_schedule(tmp_path: Path) -> None:
    body = players_of(make_client(tmp_path), FUTURE_GAME)

    by_id = {player["player_id"]: player for player in body["players"]}
    assert body["date"] == "2023-11-03"
    assert body["report_time"] == "2023-11-02T18:00:00"
    assert {"380", "381", "382", "383", "384", "385"} <= set(by_id)
    assert by_id["382"]["status"] == "Questionable"
    assert by_id["381"]["status"] is None
    # Rest days and the days since the last game use the game of the day before (a game that is also in the schedule).
    assert by_id["380"]["days_since_last_game"] == 1


def add_player_rows(data_dir: Path, rows: list[dict]) -> None:
    """Add rows to the player statistics: each row is a copy of the row of player 380 in the game 0022300048 with changes."""
    path = data_dir / SCHEMA.player_statistics_file
    statistics = pd.read_csv(path, dtype=str, keep_default_na=False)
    template = statistics[(statistics["gameId"] == PLAYED_GAME) & (statistics["personId"] == "380")].iloc[0]
    added = pd.DataFrame([{**template.to_dict(), **row} for row in rows])
    pd.concat([statistics, added]).to_csv(path, index=False)


def test_the_player_list_does_not_use_the_box_score_of_the_game(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    shutil.copytree(FIXTURE_RAW, data_dir)
    # 700 plays for the team in the game only. 701 plays for the team in the game 0022300045, in the season 2022 (not among the last 10 games of the team),
    # and 702 plays for the other team in the game 0022300045 after he played for the team in the game 0022300044.
    add_player_rows(
        data_dir,
        [
            {"personId": "700"},
            {"personId": "701", "gameId": "0022200010", "playerteamId": TEAM},
            {"personId": "702", "gameId": "0022300044", "playerteamId": TEAM},
            {"personId": "702", "gameId": "0022300045", "playerteamId": "1610612737"},
        ],
    )
    client = make_client(tmp_path, data_dir)

    ids = {player["player_id"] for player in players_of(client, PLAYED_GAME)["players"]}
    box_ids = {
        line["player_id"] for line in client.get(f"/season/{TEAM}/games/{PLAYED_GAME}/box-score").json()["players"]
    }

    assert "700" in box_ids
    assert "700" not in ids
    assert "701" not in ids
    assert "702" not in ids
    assert {"380", "381", "382", "383", "384", "385"} <= ids


def test_a_player_is_listed_when_his_last_game_was_for_the_team_in_its_last_10_games(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    shutil.copytree(FIXTURE_RAW, data_dir)
    games = pd.read_csv(data_dir / SCHEMA.games_file, dtype=str, keep_default_na=False)
    team_games = games[(games["hometeamId"] == TEAM) | (games["awayteamId"] == TEAM)].sort_values("gameId")
    before = team_games[team_games["gameId"] < PLAYED_GAME]["gameId"].tolist()
    # 703 last played in the 10th last game of the team (listed), 704 in the 11th last game (not listed).
    add_player_rows(
        data_dir,
        [
            {"personId": "703", "gameId": before[-10], "playerteamId": TEAM},
            {"personId": "704", "gameId": before[-11], "playerteamId": TEAM},
        ],
    )
    client = make_client(tmp_path, data_dir)

    ids = {player["player_id"] for player in players_of(client, PLAYED_GAME)["players"]}

    assert "703" in ids
    assert "704" not in ids


def test_the_first_game_of_a_season_lists_the_players_of_the_end_of_the_previous_season(tmp_path: Path) -> None:
    games = pd.read_csv(FIXTURE_RAW / SCHEMA.games_file, dtype=str, keep_default_na=False)
    team_games = games[(games["hometeamId"] == TEAM) | (games["awayteamId"] == TEAM)].sort_values("gameId")
    opener = team_games[team_games["gameId"].str.startswith("00223")]["gameId"].iloc[0]

    body = players_of(make_client(tmp_path), opener)

    # The players of the last game of the season 2022 are listed, with their earlier games.
    ids = {player["player_id"] for player in body["players"]}
    assert {"380", "381", "382", "383", "384", "385"} <= ids
    assert body["players"]


def test_the_prediction_errors_route_still_works_with_the_new_player_list(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    response = client.get(f"/season/{TEAM}/prediction-errors")

    assert response.status_code == 200, response.text
    for game in response.json()["games"]:
        assert game["availability"]["hits"] <= game["availability"]["total"]


def test_the_box_score_of_a_game_that_is_not_played_yet_is_404(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    assert client.get(f"/season/{TEAM}/games/{FUTURE_GAME}/box-score").status_code == 404
    assert client.get(f"/season/{TEAM}/games/{PLAYED_GAME}/box-score").status_code == 200


def test_the_name_of_an_injury_report_is_turned_into_first_and_last_name() -> None:
    assert first_last_name("Coffey, Amir") == "Amir Coffey"
    assert first_last_name("Jones Jr., Tim") == "Tim Jones Jr."
    assert first_last_name("Nene") == "Nene"


def test_the_day_before_counts_a_game_that_is_only_in_the_schedule_as_a_back_to_back(tmp_path: Path) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text())
    ml = FakeMlClient()
    client = prepared_client(make_settings(FIXTURE_RAW, config), ml)
    train_default_models(client, ["player_performance", "availability", "player_minutes"])

    # The game 0022300050 is on 2023-11-04. The game of the day before, 0022300049, has no result.
    players_of(client, "0022300050")
    after_schedule_game = {row["team_back_to_back"] for row in ml.sent_rows["availability"]}
    # The game 0022300049 is on 2023-11-03. The day before is the played game 0022300048.
    players_of(client, FUTURE_GAME)
    after_played_game = {row["team_back_to_back"] for row in ml.sent_rows["availability"]}
    # The game 0022300045 is on 2023-11-01. The day before has no game.
    players_of(client, "0022300045")
    no_game_before = {row["team_back_to_back"] for row in ml.sent_rows["availability"]}

    assert after_schedule_game == {1}
    assert after_played_game == {1}
    assert no_game_before == {0}
