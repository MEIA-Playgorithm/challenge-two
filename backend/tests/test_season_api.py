from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from config import DataViewSettings
from conftest import FIXTURE_RAW, SCHEMA, TEST_DATABASE, fixture_config_text, make_settings, prepared_client
from data.season_service import SeasonService
from db import connect, write_table
from errors import PlayerNotFoundError, TeamNotFoundError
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
        "overtime": False,
    }
    home_game = next(g for g in games if g["game_id"] == "0022100004")
    assert home_game["home"] is True
    assert home_game["opponent_id"] == "1610612740"
    assert (home_game["team_score"], home_game["opponent_score"]) == (110, 102)


def test_a_game_with_250_team_minutes_or_more_went_to_overtime() -> None:
    games = pd.DataFrame(
        {
            "game_id": ["g1", "g2"],
            "game_date": pd.to_datetime(["2025-10-22", "2025-10-25"]),
            "season_start": [2025, 2025],
            "home_team_id": ["A", "A"],
            "away_team_id": ["B", "B"],
            "home_score": [100, 110],
            "away_score": [95, 108],
        }
    )
    player_games = pd.DataFrame(
        {
            "game_id": ["g1", "g1", "g2", "g2"],
            "player_id": ["10", "20", "10", "11"],
            # The minutes of the other team do not count.
            "team_id": ["A", "B", "A", "A"],
            "minutes": [240.0, 265.0, 200.0, 65.0],
        }
    )

    season = service_with(2025, games, player_games).team_season("A")

    assert [game.overtime for game in season.games] == [False, True]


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


class StubPlayers(RawDataService):
    """A players file with the position flags and the birth date."""

    def __init__(self) -> None:
        pass

    def frame(self, name: str) -> pd.DataFrame:
        assert name == "players"
        return pd.DataFrame(
            {
                "personId": ["10", "11"],
                "firstName": ["Ann", "Bob"],
                "lastName": ["Lee", "Roe"],
                "birthDate": ["2000-01-15", None],
                "guard": [1.0, 0.0],
                "forward": [1.0, 0.0],
                "center": [0.0, 1.0],
            }
        )


def history_service() -> SeasonService:
    """Ann (10) plays 2024 for C then B, and 2025 for A then B. Bob (11) has no birth date."""
    games = pd.DataFrame(
        {
            "game_id": ["e1", "e2", "e3", "e4", "g1", "g2", "g3", "g4"],
            "game_date": pd.to_datetime(
                [
                    "2024-10-25",
                    "2024-11-01",
                    "2025-01-10",
                    "2025-01-12",
                    "2025-10-22",
                    "2025-10-25",
                    "2025-10-28",
                    "2025-11-02",
                ]
            ),
            "season_start": [2024, 2024, 2024, 2024, 2025, 2025, 2025, 2025],
            "home_team_id": ["C", "C", "B", "B", "A", "B", "B", "B"],
            "away_team_id": ["D", "D", "D", "D", "B", "A", "D", "D"],
            "home_score": [100, 101, 102, 103, 110, 99, 120, 100],
            "away_score": [90, 91, 92, 93, 100, 105, 111, 90],
        }
    )
    columns = ["game_id", "player_id", "team_id", "minutes", "points", "rebounds_total", "assists", "starting_position"]
    columns += ["field_goals_made", "field_goals_attempted", "three_pointers_made", "three_pointers_attempted"]
    columns += ["plus_minus"]
    nan = float("nan")
    rows = [
        # 2024: two games with C (one of them a few seconds), one missed game and one game with B.
        ("e1", "10", "C", 30.0, 20.0, 4.0, 2.0, "G", 8.0, 16.0, 2.0, 5.0, 6.0),
        ("e2", "10", "C", 0.0, 0.0, 0.0, 0.0, None, 0.0, 0.0, 0.0, 0.0, -2.0),
        ("e3", "10", "B", nan, 0.0, 0.0, 0.0, None, 0.0, 0.0, 0.0, 0.0, 0.0),
        ("e4", "10", "B", 20.0, 10.0, 2.0, 1.0, None, 4.0, 10.0, 0.0, 0.0, 4.0),
        # 2025: a game with A, then traded to B, then a missed game.
        ("g1", "10", "A", 30.0, 20.0, 5.0, 4.0, "F", nan, nan, nan, nan, nan),
        ("g2", "10", "B", 36.0, 30.0, 9.0, 6.0, "C", nan, nan, nan, nan, nan),
        ("g3", "10", "B", nan, 0.0, 0.0, 0.0, None, nan, nan, nan, nan, nan),
        ("g4", "10", "B", 31.0, 12.0, 3.0, 2.0, "F", nan, nan, nan, nan, nan),
    ]
    reports = pd.DataFrame(
        {
            "game_id": ["g3", "g4", "g1"],
            "game_date": pd.to_datetime(["2025-10-28", "2025-11-02", "2025-10-22"]),
            "team_id": ["B", "B", "A"],
            "person_id": ["10", "10", "10"],
            "player_name": ["Lee, Ann"] * 3,
            "status": ["Out", "Questionable", "Probable"],
            "reason": ["Injury/Illness - Left Ankle; Sprain", "Rest", "Rest"],
        }
    )
    with connect(TEST_DATABASE) as conn:
        write_table(conn, "games", games)
        write_table(conn, "player_games", pd.DataFrame(rows, columns=columns))
        write_table(conn, "injury_reports", reports)
    return SeasonService(SCHEMA, DataViewSettings(2025), TEST_DATABASE, StubPlayers())


def test_player_history_has_the_games_before_the_day_seen_from_his_team() -> None:
    history = history_service().player_history("B", "10", date(2025, 11, 2))

    assert (history.name, history.position, history.birth, history.age) == ("Ann Lee", "G-F", date(2000, 1, 15), 25)
    assert [g.game_id for g in history.games] == ["g1", "g2", "g3"]
    first, second, missed = history.games
    assert (first.team_id, first.opponent_id, first.home, first.team_score, first.opponent_score) == (
        "A",
        "B",
        True,
        110,
        100,
    )
    assert (second.team_id, second.opponent_id, second.home, second.team_score, second.opponent_score) == (
        "B",
        "A",
        True,
        99,
        105,
    )
    assert (second.start, second.played, second.minutes, second.points, second.rebounds, second.assists) == (
        True,
        True,
        36.0,
        30,
        9,
        6,
    )
    assert (missed.played, missed.minutes, missed.start) == (False, 0.0, False)


def test_earlier_seasons_count_the_games_he_entered_and_split_by_team() -> None:
    history = history_service().player_history("B", "10", date(2025, 11, 2))

    with_c, with_b = history.seasons
    # The game with 0.0 minutes counts (a few seconds), the game with no minutes does not.
    assert (with_c.season_start, with_c.team_id, with_c.games) == (2024, "C", 2)
    assert (with_c.minutes, with_c.points, with_c.rebounds, with_c.assists) == (15.0, 10.0, 2.0, 1.0)
    assert (with_c.fg_pct, with_c.three_pct, with_c.plus_minus) == (0.5, 0.4, 2.0)
    assert (with_b.team_id, with_b.games, with_b.three_pct) == ("B", 1, None)


def test_player_reports_are_those_of_the_season_up_to_the_day_with_any_team() -> None:
    history = history_service().player_history("B", "10", date(2025, 11, 2))

    assert [(r.game_id, r.status) for r in history.reports] == [
        ("g1", "Probable"),
        ("g3", "Out"),
        ("g4", "Questionable"),
    ]
    assert history.reports[1].reason == "Injury/Illness - Left Ankle; Sprain"
    assert history.reports[1].date == date(2025, 10, 28)
    assert history_service().player_history("B", "10", date(2025, 10, 27)).reports[0].game_id == "g1"


def test_player_history_without_birth_date_or_earlier_seasons() -> None:
    history = history_service().player_history("B", "11", date(2025, 11, 2))

    assert (history.name, history.position, history.birth, history.age) == ("Bob Roe", "C", None, None)
    assert (history.games, history.seasons, history.reports) == ([], [], [])


def test_unknown_player_and_unknown_team() -> None:
    service = history_service()

    with pytest.raises(PlayerNotFoundError):
        service.player_history("B", "99", date(2025, 11, 2))
    with pytest.raises(TeamNotFoundError):
        service.player_history("Z", "10", date(2025, 11, 2))


def test_player_route_answers_with_the_frontend_shape(tmp_path: Path) -> None:
    client = make_client(tmp_path, 2021)
    roster = client.get(f"/season/{HOME_TEAM}/roster", params={"before": "2026-12-31"}).json()
    player_id = roster["players"][0]["player_id"]

    response = client.get(f"/season/{HOME_TEAM}/players/{player_id}", params={"before": "2026-12-31"})

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "player_id",
        "name",
        "position",
        "birth",
        "age",
        "before",
        "season_start",
        "games",
        "seasons",
        "reports",
    }
    assert body["games"]
    assert set(body["games"][0]) == {
        "game_id",
        "date",
        "team_id",
        "opponent_id",
        "home",
        "team_score",
        "opponent_score",
        "start",
        "played",
        "minutes",
        "points",
        "rebounds",
        "assists",
    }
    assert sum(g["minutes"] > 0 for g in body["games"]) == roster["players"][0]["games"]
    assert all(g["date"] < "2026-12-31" for g in body["games"])
    for season in body["seasons"]:
        assert season["season_start"] < 2021
        assert set(season) == {
            "season_start",
            "team_id",
            "games",
            "minutes",
            "points",
            "rebounds",
            "assists",
            "fg_pct",
            "three_pct",
            "plus_minus",
        }
    assert client.get(f"/season/{HOME_TEAM}/players/nobody", params={"before": "2026-12-31"}).status_code == 404
    assert client.get(f"/season/{HOME_TEAM}/players/{player_id}").status_code == 422
    earlier = client.get(f"/season/{HOME_TEAM}/players/{player_id}", params={"before": "2026-12-31", "season": 2020})
    assert earlier.status_code == 200
    assert earlier.json()["season_start"] == 2020
    assert all(g["game_id"].startswith("00220") for g in earlier.json()["games"])


def test_an_earlier_season_has_its_games_and_reports_and_the_same_totals() -> None:
    history = history_service().player_history("B", "10", date(2025, 11, 2), season=2024)

    assert history.season_start == 2024
    assert [g.game_id for g in history.games] == ["e1", "e2", "e3", "e4"]
    # The game with 0.0 minutes was played (a few seconds), the game with no minutes was not.
    assert [g.played for g in history.games] == [True, True, False, True]
    assert sum(g.played for g in history.games) == sum(s.games for s in history.seasons if s.season_start == 2024)
    assert (history.games[0].team_id, history.games[0].opponent_id, history.games[0].home) == ("C", "D", True)
    assert history.reports == []
    assert len(history.seasons) == 2


def test_a_season_after_the_last_one_is_the_last_one() -> None:
    history = history_service().player_history("B", "10", date(2025, 11, 2), season=2030)

    assert history.season_start == 2025
