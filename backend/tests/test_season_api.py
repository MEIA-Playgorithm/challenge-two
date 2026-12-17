from datetime import date
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from config import DataViewSettings
from conftest import FIXTURE_RAW, SCHEMA, TEST_DATABASE, fixture_config_text, make_settings, prepared_client
from data.season_service import SeasonService
from db import connect, write_table
from preparation.raw_data_service import RawDataService

HOME_TEAM = "1610612738"
OTHER_TEAM = "1610612737"


class StubRawData(RawDataService):
    def __init__(self) -> None:
        pass

    def frame(self, name: str) -> pd.DataFrame:
        assert name == "players"
        return pd.DataFrame({"personId": ["10", "11"], "firstName": ["Ann", "Bob"], "lastName": ["Lee", "Roe"]})


def service_with(last_season: int, games: pd.DataFrame, player_games: pd.DataFrame) -> SeasonService:
    """Write the frames to the test database and return a season service that reads them."""
    with connect(TEST_DATABASE) as conn:
        write_table(conn, "games", games)
        write_table(conn, "player_games", player_games)
    return SeasonService(SCHEMA, DataViewSettings(last_season), TEST_DATABASE, StubRawData())


def trade_service() -> SeasonService:
    games = pd.DataFrame(
        {
            "game_id": ["g1", "g2", "g3"],
            "game_date": pd.to_datetime(["2025-10-22", "2025-10-25", "2025-10-28"]),
            "season_start": [2025, 2025, 2025],
            "home_team_id": ["A", "B", "A"],
            "away_team_id": ["B", "A", "B"],
        }
    )
    rows = [
        ("g1", "10", "A", 30.0, 20.0, 5.0, 4.0, "F"),
        ("g1", "11", "A", 20.0, 10.0, 3.0, 2.0, ""),
        ("g2", "10", "B", 36.0, 30.0, 9.0, 6.0, "C"),
        ("g2", "11", "A", 10.0, 6.0, 1.0, 0.0, ""),
        ("g3", "11", "A", 0.0, 0.0, 0.0, 0.0, ""),
    ]
    player_games = pd.DataFrame(
        rows,
        columns=[
            "game_id",
            "player_id",
            "team_id",
            "minutes",
            "points",
            "rebounds_total",
            "assists",
            "starting_position",
        ],
    )
    return service_with(2025, games, player_games)


def make_client(tmp_path: Path, last_season: int) -> TestClient:
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text(last_season))
    return prepared_client(make_settings(FIXTURE_RAW, config))


def test_team_games_are_sorted_and_seen_from_the_team(tmp_path: Path) -> None:
    client = make_client(tmp_path, 2021)

    response = client.get(f"/season/{HOME_TEAM}/games")

    assert response.status_code == 200
    body = response.json()
    assert body["season_start"] == 2021
    assert body["team_id"] == HOME_TEAM
    games = body["games"]
    assert [g["game_id"] for g in games] == sorted(g["game_id"] for g in games)
    assert [g["date"] for g in games] == sorted(g["date"] for g in games)
    assert all(g["game_id"].startswith("00221") for g in games)
    assert games[0] == {
        "game_id": "0022100001",
        "date": "2021-10-20",
        "home": False,
        "opponent_id": OTHER_TEAM,
        "team_score": 113,
        "opponent_score": 99,
        # The schedule files hold no game of the season 2021.
        "tip": None,
    }
    home_game = next(g for g in games if g["game_id"] == "0022100004")
    assert home_game["home"] is True
    assert home_game["opponent_id"] == "1610612740"
    assert (home_game["team_score"], home_game["opponent_score"]) == (110, 102)


def test_unknown_team_returns_404(client: TestClient) -> None:
    response = client.get("/season/1/games")

    assert response.status_code == 404
    assert response.json()["detail"] == "No games found for team 1 in season 2025"


def test_games_of_other_seasons_are_excluded(tmp_path: Path) -> None:
    client = make_client(tmp_path, 2022)

    body = client.get(f"/season/{HOME_TEAM}/games").json()

    assert body["season_start"] == 2022
    assert body["games"]
    assert all(g["game_id"].startswith("00222") for g in body["games"])


def test_games_on_the_same_date_are_ordered_by_game_id() -> None:
    games = pd.DataFrame(
        {
            "game_id": ["0022100009", "0022100003"],
            "game_date": pd.to_datetime(["2021-10-20", "2021-10-20"]),
            "season_start": [2021, 2021],
            "home_team_id": [HOME_TEAM, OTHER_TEAM],
            "away_team_id": [OTHER_TEAM, HOME_TEAM],
            "home_score": [100, 90],
            "away_score": [95, 99],
        }
    )
    service = service_with(2021, games, pd.DataFrame({"game_id": [], "player_id": [], "team_id": []}))

    season = service.team_season(HOME_TEAM)

    assert [g.game_id for g in season.games] == ["0022100003", "0022100009"]


def test_roster_has_stats_and_is_sorted(tmp_path: Path) -> None:
    client = make_client(tmp_path, 2021)
    response = client.get(f"/season/{HOME_TEAM}/roster", params={"before": "2026-12-31"})

    assert response.status_code == 200
    body = response.json()
    assert (body["season_start"], body["team_id"], body["before"]) == (2021, HOME_TEAM, "2026-12-31")
    players = body["players"]
    assert players
    assert set(players[0]) == {
        "player_id",
        "name",
        "position",
        "games",
        "starts",
        "minutes",
        "points",
        "rebounds",
        "assists",
        "last_game_date",
    }
    assert [p["minutes"] for p in players] == sorted((p["minutes"] for p in players), reverse=True)


def test_roster_before_the_first_game_is_empty(tmp_path: Path) -> None:
    client = make_client(tmp_path, 2021)
    body = client.get(f"/season/{HOME_TEAM}/roster", params={"before": "2000-01-01"}).json()

    assert body["players"] == []


def test_roster_of_an_unknown_team_returns_404(client: TestClient) -> None:
    response = client.get("/season/1/roster", params={"before": "2026-01-01"})

    assert response.status_code == 404


def test_roster_needs_a_valid_date(tmp_path: Path) -> None:
    client = make_client(tmp_path, 2021)
    assert client.get(f"/season/{HOME_TEAM}/roster").status_code == 422
    assert client.get(f"/season/{HOME_TEAM}/roster", params={"before": "x"}).status_code == 422


def test_roster_excludes_games_on_or_after_the_date() -> None:
    roster = trade_service().team_roster("A", date(2025, 10, 25))

    assert [p.player_id for p in roster.players] == ["10", "11"]
    assert roster.players[0].games == 1
    assert roster.players[1].games == 1


def test_traded_player_moves_to_the_new_team() -> None:
    service = trade_service()

    team_a = service.team_roster("A", date(2025, 11, 1))
    team_b = service.team_roster("B", date(2025, 11, 1))

    assert [p.name for p in team_a.players] == ["Bob Roe"]
    ann = team_b.players[0]
    assert (ann.name, ann.position, ann.games, ann.starts) == ("Ann Lee", "C", 1, 1)
    assert (ann.minutes, ann.points, ann.rebounds, ann.assists) == (36.0, 30.0, 9.0, 6.0)
    assert ann.last_game_date == date(2025, 10, 25)


def test_roster_averages_games_for_the_team_only() -> None:
    roster = trade_service().team_roster("A", date(2025, 11, 1))

    bob = roster.players[0]
    assert (bob.games, bob.starts, bob.minutes, bob.points) == (2, 0, 15.0, 8.0)
    assert bob.position is None
