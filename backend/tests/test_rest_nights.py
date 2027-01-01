from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from ai.decision.rest_nights import NOBODY, Resting, allowed_nights, rest_choice
from ai.decision.rest_service import key_players
from ai.evaluation.rest_study import repair, score_factor, star_absences
from conftest import FakeDecisionsClient
from test_next_games import FIRST_GAME
from test_plan import MINUTES, TEAM, WEIGHTS, game_player, make_client, plan_player

if TYPE_CHECKING:
    from fastapi import FastAPI

STAR, OTHER = frozenset(["star"]), frozenset(["other"])
BOTH = STAR | OTHER
# 2 games. The second one is nearly lost, so a rest there costs less. Both players on 1 night cost more than the sum.
CHANCES: list[dict[Resting, float | None]] = [
    {NOBODY: 0.6, STAR: 0.5, OTHER: 0.55, BOTH: 0.35},
    {NOBODY: 0.2, STAR: 0.18, OTHER: 0.19, BOTH: 0.05},
]


@pytest.fixture
def decisions() -> FakeDecisionsClient:
    return FakeDecisionsClient()


@pytest.fixture
def season_client(tmp_path: Path, decisions: FakeDecisionsClient) -> TestClient:
    return make_client(tmp_path, decisions)


def rest_path(game: str = FIRST_GAME) -> str:
    return f"/season/{TEAM}/games/{game}/rest"


def test_at_most_2_players_rest_on_the_same_night() -> None:
    assert len(allowed_nights(2, 3)) == 9
    nights = allowed_nights(3, 2)
    assert len(nights) == 6
    assert (0, 0, 0) not in nights
    assert allowed_nights(3, 1) == []


def test_a_choice_scores_the_players_who_rest_together() -> None:
    together = rest_choice("a", ("star", "other"), (1, 1), CHANCES, ["g1", "g2"], 1)
    apart = rest_choice("b", ("star", "other"), (1, 0), CHANCES, ["g1", "g2"], 1)

    assert together is not None
    assert apart is not None
    assert together.nights == {"star": "g2", "other": "g2"}
    assert together.win_chances == (0.6, 0.05)
    assert together.expected_wins == pytest.approx(0.65)
    assert together.target_probability == pytest.approx(1 - 0.4 * 0.95)
    assert apart.expected_wins == pytest.approx(0.73)


def test_a_night_with_no_plan_is_no_choice() -> None:
    chances: list[dict[Resting, float | None]] = [{**CHANCES[0], STAR: None}, CHANCES[1]]

    assert rest_choice("a", ("star",), (0,), chances, ["g1", "g2"], 1) is None
    assert rest_choice("a", ("star",), (1,), chances, ["g1", "g2"], 1) is not None


def test_the_key_players_can_play_and_are_not_locked_out() -> None:
    players = [
        game_player(player_id="bench", minutes=12.0),
        game_player(player_id="star", minutes=36.0),
        game_player(player_id="injured", minutes=34.0, availability=0.0),
        game_player(player_id="locked", minutes=33.0),
    ]

    assert [player.player_id for player in key_players(players, {"locked": "out"})] == ["star", "bench"]


def test_the_rest_route(season_client: TestClient, decisions: FakeDecisionsClient) -> None:
    table = season_client.post(rest_path(), json={"games": 5, "target": 1}).json()

    # The season has 2 games left.
    assert [game["back_to_back"] for game in table["games"]] == [False, True]
    assert table["choices"] == []
    assert table["nobody"]["win_chances"] == [game["win_chance"] for game in table["games"]]
    assert all(len(player["costs"]) == 2 for player in table["players"])

    # The same question again reads every plan from the cache.
    sent = len(decisions.requests)
    assert season_client.post(rest_path(), json={"games": 5, "target": 1}).json() == table
    assert len(decisions.requests) == sent

    known = [player for player in table["players"] if player["cheapest"] is not None]
    assert known
    star = known[0]
    body = season_client.post(rest_path(), json={"games": 5, "target": 1, "resting": [star["player_id"]]}).json()
    best, worst = body["choices"][0], body["choices"][-1]
    assert (best["name"], worst["name"]) == ("best", "worst")
    assert best["target_probability"] >= worst["target_probability"]
    assert set(best["nights"]) == {star["player_id"]}


def test_a_locked_starter_cannot_rest_tonight(season_client: TestClient) -> None:
    star = season_client.post(rest_path(), json={"games": 2, "target": 1}).json()["players"][0]["player_id"]
    body = season_client.post(
        rest_path(), json={"games": 2, "target": 1, "resting": [star], "locks": {star: "starter"}}
    ).json()

    player = next(player for player in body["players"] if player["player_id"] == star)
    assert player["costs"][0] is None
    assert all(choice["nights"][star] != FIRST_GAME for choice in body["choices"])


def test_the_rest_route_errors(season_client: TestClient) -> None:
    assert season_client.post(rest_path(), json={"games": 2, "target": 3}).status_code == 422
    assert season_client.post(rest_path(), json={"games": 2, "target": 1, "resting": ["nobody"]}).status_code == 422
    too_many = {"games": 2, "target": 1, "resting": list("abcde")}
    assert season_client.post(rest_path(), json=too_many).status_code == 422
    assert season_client.post(rest_path("missing"), json={"games": 2, "target": 1}).status_code == 404


def test_the_absences_route(season_client: TestClient) -> None:
    path = f"/season/{TEAM}/games/{FIRST_GAME}/plan"
    plan = season_client.post(path, json={}).json()["plan"]
    body = season_client.post(f"{path}/absences", json={}).json()
    # The app keeps the answer, and another choice of the coach gives another one.
    assert season_client.post(f"{path}/absences", json={}).json() == body
    locked = {"locks": {plan["minutes"][0]["player_id"]: "starter"}}
    assert season_client.post(f"{path}/absences", json=locked).status_code == 200
    assert len(cast("FastAPI", season_client.app).state.absence_service._cache._results) == 2

    planned = {item["player_id"]: item["minutes"] for item in plan["minutes"]}
    assert {item["player_id"]: item["minutes"] for item in body["plans"]} == planned
    known = [item for item in body["plans"] if item["cost"] is not None]
    costs = [item["cost"] for item in known]
    assert costs == sorted(costs, reverse=True)
    for item in known:
        assert item["cost"] == pytest.approx(body["win_chance"] - item["win_chance"])
        assert item["player_id"] not in [gain["player_id"] for gain in item["gains"]]
        assert not set(item["new_starters"]) & {starter["player_id"] for starter in plan["starters"]}

    none = season_client.post(f"{path}/absences", json={"locks": {"nobody": "starter"}}).json()
    assert none == {"win_chance": None, "plans": []}


def test_the_repair_shares_the_minutes_inside_the_limits() -> None:
    players = [plan_player(player_id=name) for name in "abcd"]
    planned = {"a": 12.0, "b": 34.0, "c": 20.0, "d": 10.0}

    repaired = repair(planned, "a", players, MINUTES)

    # b reaches the limit of 36, and c and d share the other 10 minutes in proportion.
    assert repaired["b"] == pytest.approx(MINUTES.max_player)
    assert repaired["c"] / repaired["d"] == pytest.approx(2.0)
    assert sum(repaired.values()) == pytest.approx(76.0)


def test_a_star_absence_is_the_first_game_that_the_best_player_misses() -> None:
    games = pd.DataFrame(
        {
            "game_id": ["g1", "g2", "g3"],
            "game_date": pd.to_datetime(["2024-01-01", "2024-01-03", "2024-01-05"]),
            "season_start": 2023,
            "home_team_id": "t",
            "away_team_id": ["x", "y", "z"],
        }
    )
    rows = [("g1", "star", 30, 36.0), ("g1", "other", 10, 30.0), ("g1", "third", 5, 25.0)]
    rows += [("g2", "other", 12, 34.0), ("g3", "other", 12, 34.0)]
    box = pd.DataFrame(rows, columns=["game_id", "player_id", "points", "minutes"])
    box = box.assign(team_id="t", rebounds_total=0.0, assists=0.0)
    reports = pd.DataFrame({"game_id": ["g2", "g3"], "team_id": "t", "person_id": "star", "status": "Out"})

    found = star_absences(games, box, reports, WEIGHTS, 1)

    assert found[["game_id", "player_id", "home", "others_out"]].to_numpy().tolist() == [["g2", "star", True, 1]]


def test_the_price_factor_comes_from_the_first_games_only() -> None:
    def games(margin: float) -> pd.DataFrame:
        day = pd.Timestamp(date(2024, 1, 1))
        return pd.DataFrame({"game_date": [day], "margin": [margin], "margin_with": [5.0], "margin_without": [4.0]})

    score = score_factor(games(2.0), games(3.0))

    # The first game lost 3 points where the model said 1. The other one lost 2, so both are off by 1.
    assert score["factor"] == pytest.approx(3.0)
    assert score["mae_before"] == pytest.approx(1.0)
    assert score["mae_after"] == pytest.approx(1.0)
