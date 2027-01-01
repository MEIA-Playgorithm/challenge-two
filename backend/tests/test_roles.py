from pathlib import Path

import pytest

from ai.prediction.prediction import PlayerPrediction
from ai.prediction.roles import player_role
from test_plan import LAST_GAME, TEAM, make_client


@pytest.mark.parametrize(
    ("points", "rebounds", "assists", "position", "role"),
    [
        (30.0, 12.0, 5.5, "C", "Creator"),
        (30.0, 9.5, 2.0, "F", "Interior big"),
        (30.0, 2.0, 2.0, "C", "Interior big"),
        (19.0, 4.0, 2.0, "G", "Scoring wing"),
        (10.0, 4.0, 2.0, "F", "Connector"),
    ],
)
def test_the_first_rule_that_fits_wins(
    points: float, rebounds: float, assists: float, position: str, role: str
) -> None:
    # 36 minutes: the values are the rates for 36 minutes.
    assert player_role(PlayerPrediction(points, rebounds, assists, "model"), 36.0, position) == role


def test_a_player_with_few_minutes_has_no_role() -> None:
    assert player_role(PlayerPrediction(2.0, 1.0, 1.0, "model"), 3.9, "G") is None
    assert player_role(None, 30.0, "G") is None


def test_the_roles_route(tmp_path: Path) -> None:
    client = make_client(tmp_path)

    body = client.get(f"/season/{TEAM}/games/{LAST_GAME}/roles").json()

    assert body["learned"] is False
    players = body["players"]
    assert {player["own_team"] for player in players} == {True, False}
    assert {summary["role"] for summary in body["roles"]} == {player["role"] for player in players}
    assert set(body["roles"][0]["centre"]) == {"points_per_36", "rebounds_per_36", "assists_per_36"}
    # x and y are sums of z values, so their means are 0.
    assert sum(player["x"] for player in players) == pytest.approx(0.0, abs=0.1)
    assert sum(player["y"] for player in players) == pytest.approx(0.0, abs=0.1)
    listed = client.get(f"/season/{TEAM}/games/{LAST_GAME}/players").json()["players"]
    roles = {player["player_id"]: player["role"] for player in listed}
    assert all(roles[player["player_id"]] == player["role"] for player in players if player["own_team"])
