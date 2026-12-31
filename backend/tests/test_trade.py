from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai.decision.trade import MIN_GAIN, Swap, all_swaps, best_swaps, can_be_traded, trade_verdict
from ai.decision.trade_service import wins_gained
from ai.prediction.prediction import GamePlayer, PlayerPrediction, Range
from ai.training.training import ModelVersion
from conftest import TEST_DATABASE
from db import connect
from test_plan import LAST_GAME, TEAM, make_client


@pytest.fixture
def season_client(tmp_path: Path) -> TestClient:
    return make_client(tmp_path)


def trade_path(end: str = "") -> str:
    return f"/season/{TEAM}/games/{LAST_GAME}/trade{end}"


def player_ids(client: TestClient, team_id: str) -> list[str]:
    """Return the players of a team who play, on the day of the game."""
    body = client.get(trade_path(f"/players/{team_id}")).json()
    return [player["player_id"] for player in body["players"] if player["availability"] and player["prediction"]]


def opponent(client: TestClient) -> str:
    games = client.get(f"/season/{TEAM}/games").json()["games"]
    return next(game["opponent_id"] for game in games if game["game_id"] == LAST_GAME)


def test_a_trade_plans_both_teams_before_and_after(season_client: TestClient) -> None:
    partner = opponent(season_client)
    send = player_ids(season_client, TEAM)[:2]
    receive = player_ids(season_client, partner)[:2]

    body = season_client.post(trade_path(), json={"partner_id": partner, "send": send, "receive": receive}).json()

    for side, team_id, sent, received in (
        (body["ours"], TEAM, send, receive),
        (body["theirs"], partner, receive, send),
    ):
        assert side["team_id"] == team_id
        assert set(sent) <= {player["player_id"] for player in side["before"]["players"]}
        after_ids = {player["player_id"] for player in side["after"]["players"]}
        assert not set(sent) & after_ids
        assert set(received) <= after_ids
    ours = body["ours"]
    # The team has 5 players left who play, so the received players are in the plan.
    assert set(receive) <= {item["player_id"] for item in ours["after"]["plan"]["minutes"]}
    difference = ours["after"]["plan"]["objective"] - ours["before"]["plan"]["objective"]
    assert ours["value_change"] == pytest.approx(difference, abs=0.01)
    assert body["verdict"] == trade_verdict(ours["margin_change"], body["theirs"]["margin_change"])


def test_a_trade_with_no_plan_has_no_change(season_client: TestClient) -> None:
    send = player_ids(season_client, TEAM)[:3]

    body = season_client.post(trade_path(), json={"partner_id": opponent(season_client), "send": send}).json()

    assert body["verdict"] == "no_plan"
    assert body["ours"]["after"]["plan"] is None
    assert body["ours"]["value_change"] is None
    assert body["ours"]["margin_change"] is None


def test_the_trade_errors(season_client: TestClient) -> None:
    partner = opponent(season_client)
    ours = player_ids(season_client, TEAM)[0]
    theirs = player_ids(season_client, partner)[0]

    for request in (
        {"partner_id": partner},
        {"partner_id": partner, "send": [theirs]},
        {"partner_id": partner, "receive": [ours]},
        {"partner_id": TEAM, "send": [ours]},
        {"partner_id": "nobody", "send": [ours]},
    ):
        assert season_client.post(trade_path(), json=request).status_code == 422


def test_the_search_returns_only_trades_that_help_both_teams(season_client: TestClient) -> None:
    body = season_client.post(trade_path("/search"), json={"partner_id": opponent(season_client)}).json()

    assert body["swaps"] >= body["promising"] >= body["checked"] >= len(body["trades"])
    for trade in body["trades"]:
        assert trade["result"]["verdict"] == "both_gain"


def test_the_players_of_a_team_use_only_reports_known_on_the_day(season_client: TestClient) -> None:
    partner = opponent(season_client)
    player = player_ids(season_client, partner)[0]
    path = trade_path(f"/players/{partner}")
    day = date.fromisoformat(season_client.get(path).json()["date"])

    def status(days: int) -> str | None:
        """Return the status of the player with 1 report, for a game this many days after the day of our game."""
        with connect(TEST_DATABASE) as conn:
            conn.execute("DELETE FROM injury_reports WHERE team_id = %s", (partner,))
            conn.execute(
                "INSERT INTO injury_reports (game_id, game_date, team_id, person_id, status, report_time) "
                "VALUES ('report', %s::timestamp + make_interval(days => %s), %s, %s, 'Out', %s)",
                (day, days, partner, player, day),
            )
        players = season_client.get(path).json()["players"]
        return next(p["status"] for p in players if p["player_id"] == player)

    assert status(0) == "Out"
    assert status(-3) == "Out"
    assert status(1) is None
    assert status(-11) is None


def make_player(name: str, minutes: float, rate: float) -> GamePlayer:
    return GamePlayer(
        player_id=name,
        name=name,
        position="F",
        age=None,
        minutes=minutes,
        points=None,
        rebounds=None,
        assists=None,
        fatigue=0.0,
        days_since_last_game=2,
        form=0.0,
        status=None,
        status_reason=None,
        cutoff=date(2026, 1, 1),
        missed_games=0,
        availability=1.0,
        prediction=PlayerPrediction(points=minutes * rate, rebounds=0.0, assists=0.0, source="model"),
        spread=None,
        minutes_prediction=Range(minutes, minutes, minutes),
        ranges=None,
        value_per_minute=rate,
        role=None,
        margin_value=20 * (rate - 0.8),
    )


@pytest.fixture
def even_team() -> Callable[[str], tuple[GamePlayer, ...]]:
    """Make a team of 8 equal players with 30 minutes."""
    return lambda name: tuple(make_player(f"{name}{number}", 30, 0.8) for number in range(8))


def test_equal_teams_have_nothing_to_trade(even_team: Callable[[str], tuple[GamePlayer, ...]]) -> None:
    swaps = list(all_swaps(even_team("a"), even_team("b"), set(), set()))

    # 8 single players and 28 pairs for each team.
    assert len(swaps) == 36 * 36
    assert max(swap.our_gain for swap in swaps) == pytest.approx(0)


def test_sending_away_a_weak_player_is_no_gain(even_team: Callable[[str], tuple[GamePlayer, ...]]) -> None:
    ours = (make_player("weak", 30, 0.2), *even_team("a")[1:])

    swaps = [swap for swap in all_swaps(ours, even_team("b"), set(), set()) if swap.send == ("weak",)]

    # The team can leave him on the bench, so an average player adds nothing to it. The other team loses.
    assert max(swap.our_gain for swap in swaps) == pytest.approx(0)
    assert max(swap.their_gain for swap in swaps) < 0


def test_a_wanted_player_is_in_every_swap_and_an_untouchable_one_in_none(
    even_team: Callable[[str], tuple[GamePlayer, ...]],
) -> None:
    swaps = list(all_swaps(even_team("a"), even_team("b"), {"a0"}, {"b0"}))

    assert swaps
    assert all("a0" not in swap.send and "b0" in swap.receive for swap in swaps)


def test_the_finder_trades_only_players_with_real_minutes() -> None:
    assert can_be_traded(make_player("regular", 12, 0.8))
    assert not can_be_traded(make_player("bench", 11, 1.5))
    assert not can_be_traded(replace(make_player("hurt", 30, 0.8), availability=0.0))


def test_the_best_swap_has_the_largest_product_of_the_gains() -> None:
    lopsided = Swap(("a",), ("x",), 9.0, 1.0)
    fair = Swap(("b",), ("y",), 4.0, 4.0)
    same_player = Swap(("c",), ("y",), 3.0, 3.0)

    assert best_swaps([lopsided, same_player, fair], 5) == [fair, lopsided]


def test_the_verdict_needs_a_gain_above_the_rounding_of_the_plan() -> None:
    assert trade_verdict(MIN_GAIN, MIN_GAIN) == "both_gain"
    assert trade_verdict(1.0, MIN_GAIN / 2) == "only_you"
    assert trade_verdict(MIN_GAIN / 2, 1.0) == "no_gain"
    assert trade_verdict(-1.0, 1.0) == "you_lose"
    assert trade_verdict(None, 1.0) == "no_plan"


def test_small_gains_near_the_end_of_the_season_still_rank_the_trades() -> None:
    residual_std = {"home_margin": 14.0}
    model = ModelVersion(
        "game_result", "games", "linear", [], ["home_margin"], 2019, 2024, 2025, {}, {}, {}, residual_std, {}
    )

    small, large = (wins_gained(model, (0.0, 3.0), change) for change in (0.05, 0.08))

    # Both gains are under 0.005 wins, so 2 decimals would make them equal.
    assert 0 < small < large < 0.005
