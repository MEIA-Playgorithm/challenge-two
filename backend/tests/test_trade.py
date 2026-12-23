from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from test_plan import LAST_GAME, TEAM, make_client


@pytest.fixture
def season_client(tmp_path: Path) -> TestClient:
    return make_client(tmp_path)


def trade_path() -> str:
    return f"/season/{TEAM}/games/{LAST_GAME}/trade"


def player_ids(client: TestClient, team_id: str) -> list[str]:
    """Return the players of a team of the game who play."""
    body = client.get(f"/season/{team_id}/games/{LAST_GAME}/players").json()
    return [player["player_id"] for player in body["players"] if player["availability"] and player["prediction"]]


def opponent_players(client: TestClient) -> list[str]:
    games = client.get(f"/season/{TEAM}/games").json()["games"]
    opponent = next(game["opponent_id"] for game in games if game["game_id"] == LAST_GAME)
    return player_ids(client, opponent)


def test_a_trade_plans_the_game_before_and_after(season_client: TestClient) -> None:
    send = player_ids(season_client, TEAM)[:2]
    receive = opponent_players(season_client)[:2]

    body = season_client.post(trade_path(), json={"send": send, "receive": receive}).json()

    before, after = body["before"], body["after"]
    assert set(send) <= {player["player_id"] for player in before["players"]}
    after_ids = {player["player_id"] for player in after["players"]}
    assert not set(send) & after_ids
    assert set(receive) <= after_ids
    # The team has 5 players left who play, so the received players are in the plan.
    assert set(receive) <= {item["player_id"] for item in after["plan"]["minutes"]}
    assert body["value_change"] == pytest.approx(after["plan"]["objective"] - before["plan"]["objective"], abs=0.01)


def test_a_trade_with_no_plan_has_no_value_change(season_client: TestClient) -> None:
    send = player_ids(season_client, TEAM)[:3]

    body = season_client.post(trade_path(), json={"send": send}).json()

    assert body["after"]["plan"] is None
    assert body["value_change"] is None


def test_the_trade_errors(season_client: TestClient) -> None:
    ours = player_ids(season_client, TEAM)[0]
    theirs = opponent_players(season_client)[0]

    for request in ({}, {"send": [theirs]}, {"receive": [ours]}):
        assert season_client.post(trade_path(), json=request).status_code == 422
