from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from ai.decision.planning import RestPlayer
from ai.decision.rest_problem import (
    back_to_back_rests,
    baseline_plan,
    build_rest_problem,
    meets_rules,
    read_rest_plan,
    solve_rest_plan,
)
from ai.prediction.horizon_chance_service import HorizonChanceService
from config import DataViewSettings
from conftest import (
    SCHEMA,
    TEST_DATABASE,
    FakeDecisionsClient,
    FakeMlClient,
    add_stub_model,
    copy_fixture_with_absences,
    fixture_config_text,
    make_settings,
    trained_client,
)
from db import connect, write_table
from test_game_data_preparation import league

TEAM = "1610612738"
# The games of the fixture team in the test season, on these days: 20, 21, 22, 23, 24 and 25 October, then 1 and 2
# November. The 6 October games follow each other on consecutive days.
GAME_OCT_23 = "0022300040"
GAME_OCT_25 = "0022300044"
GAME_NOV_1 = "0022300045"
GAME_OCT_20_OF_OTHER_TEAM_PAIR = "0022300033"


def make_players(managed: int = 0, count: int = 6) -> list[RestPlayer]:
    """Players p0, p1, ... with values 10, 9, 8, ... The first `managed` players are load-managed."""
    return [RestPlayer(f"p{i}", 10.0 - i, i < managed, "free") for i in range(count)]


def test_the_problem_has_a_variable_for_each_player_and_game() -> None:
    players = make_players(count=3)

    problem = build_rest_problem(players, [1.0, 2.0], [False, False], 2, 3)

    assert problem["variables"] == ["plays_0_0", "plays_0_1", "plays_1_0", "plays_1_1", "plays_2_0", "plays_2_1"]
    # The goal is value * weight of the game.
    assert problem["maximize"] == {
        "plays_0_0": 10.0,
        "plays_0_1": 20.0,
        "plays_1_0": 9.0,
        "plays_1_1": 18.0,
        "plays_2_0": 8.0,
        "plays_2_1": 16.0,
    }


def test_the_rotation_bounds_hold_in_every_game() -> None:
    players = make_players(managed=3, count=9)

    constraints = build_rest_problem(players, [1.0, 1.0, 1.0], [False, True, False], 3, 5)["constraints"]

    rotation = [c for c in constraints if len(c["terms"]) == 9]
    assert len(rotation) == 3
    assert rotation[1] == {"terms": {f"plays_{p}_1": 1 for p in range(9)}, "lower": 3, "upper": 5}


def test_a_load_managed_player_plays_at_most_1_night_of_a_back_to_back() -> None:
    players = make_players(managed=2, count=4)

    constraints = build_rest_problem(players, [1.0] * 4, [False, True, False, True], 1, 4)["constraints"]

    pairs = [c for c in constraints if len(c["terms"]) == 2]
    assert pairs == [
        {"terms": {"plays_0_0": 1, "plays_0_1": 1}, "upper": 1},
        {"terms": {"plays_0_2": 1, "plays_0_3": 1}, "upper": 1},
        {"terms": {"plays_1_0": 1, "plays_1_1": 1}, "upper": 1},
        {"terms": {"plays_1_2": 1, "plays_1_3": 1}, "upper": 1},
    ]


def test_the_locks_hold_in_game_0_only() -> None:
    players = [RestPlayer("out", 100.0, False, "out"), RestPlayer("starter", 0.1, False, "starter")] + [
        RestPlayer(f"p{i}", 5.0, False, "free") for i in range(4)
    ]

    constraints = build_rest_problem(players, [1.0, 1.0], [False, False], 2, 2)["constraints"]

    assert constraints[2:] == [
        {"terms": {"plays_0_0": 1}, "lower": 0, "upper": 0},
        {"terms": {"plays_1_0": 1}, "lower": 1, "upper": 1},
    ]


def test_the_plan_is_read_from_the_values() -> None:
    players = make_players(count=2)

    plays = read_rest_plan(players, [1.0, 1.0], {"plays_0_0": 1, "plays_0_1": 0, "plays_1_0": 0, "plays_1_1": 1})

    assert plays == [[True, False], [False, True]]


def test_the_solver_answer_gives_the_plan_and_the_time() -> None:
    decisions = FakeDecisionsClient()
    decisions.program_answers["plays"] = lambda request: dict.fromkeys(request["variables"], 1)
    players = make_players(count=3)

    plays, seconds = solve_rest_plan(decisions, players, [1.0, 1.0], [False, False], 2, 3)

    assert plays == [[True, True]] * 3
    assert seconds == 0.002


def test_an_infeasible_case_has_no_plan() -> None:
    decisions = FakeDecisionsClient()
    decisions.program_answers["plays"] = lambda _request: None
    players = make_players(managed=4, count=4)

    plays, seconds = solve_rest_plan(decisions, players, [1.0, 1.0], [False, True], 3, 4)

    assert plays is None
    assert seconds == 0.002


def test_the_solver_rests_the_managed_player_on_the_night_with_the_lower_weight() -> None:
    decisions = FakeDecisionsClient()
    players = [RestPlayer("star", 100.0, True, "free")] + [RestPlayer(f"p{i}", 1.0, False, "free") for i in range(3)]

    low_first, _ = solve_rest_plan(decisions, players, [0.6, 1.4], [False, True], 1, 1)
    low_second, _ = solve_rest_plan(decisions, players, [1.4, 0.6], [False, True], 1, 1)

    assert low_first is not None
    assert low_second is not None
    assert low_first[0] == [False, True]
    assert low_second[0] == [True, False]


def test_the_baseline_follows_the_rules_and_the_locks() -> None:
    players = make_players(managed=2, count=8)
    players[7] = RestPlayer("p7", 3.0, False, "starter")
    players[0] = RestPlayer("p0", 10.0, True, "out")
    base = baseline_plan(players, [False, True], 5)

    assert base[0] == [False, False]
    assert base[7][0]
    assert base[1] == [True, False]
    assert sum(row[0] for row in base) == 5


def test_the_baseline_that_breaks_the_rotation_limit_is_not_valid() -> None:
    # 3 of 4 players are managed: on the second night only 1 player can play, and the game needs 2.
    players = make_players(managed=3, count=4)
    base = baseline_plan(players, [False, True], 3)

    assert not meets_rules(players, [False, True], 2, 3, base)


def test_the_back_to_back_rests_count_only_load_managed_rests_in_a_pair() -> None:
    players = [
        RestPlayer("a", 1.0, True, "free"),
        RestPlayer("b", 1.0, True, "free"),
        RestPlayer("c", 1.0, False, "free"),
        RestPlayer("d", 1.0, True, "out"),
    ]
    back_to_back = [False, True, False, False]
    plays = [
        [True, False, False, True],
        [False, True, True, True],
        [False, False, False, False],
        [True, True, False, False],
    ]

    # Player a rests in game 1 (a pair): 1. Player b rests in game 0 (a pair): 1. Player c is not load-managed: 0.
    # Player d rests in games 2 and 3, which are not in a pair: 0.
    assert back_to_back_rests(players, back_to_back, plays) == 2


def play_all(request: dict) -> dict[str, int]:
    """Answer the rest problem: every player plays every game."""
    return dict.fromkeys(request["variables"], 1)


# The test season is 2023. The prepared games and the team games come from the data of the fixture.
def make_client(tmp_path: Path, rest_games: int, decisions: FakeDecisionsClient) -> TestClient:
    # The fixture team has 6 players. They all played the day before, so each one is load-managed.
    # min_rotation is 3 here (it is 8 in the config): with 6 players, 3 can play on each night of a back-to-back.
    # The replace changes every min_rotation, so the ranking and the minutes settings use the same value.
    config = tmp_path / "config.yaml"
    text = fixture_config_text()
    text = text.replace("min_rotation: 8", "min_rotation: 3").replace("    games: 5\n", f"    games: {rest_games}\n")
    config.write_text(text)
    return trained_client(make_settings(copy_fixture_with_absences(tmp_path), config), decisions)


@pytest.fixture
def decisions() -> FakeDecisionsClient:
    fake = FakeDecisionsClient()
    fake.program_answers["plays"] = play_all
    return fake


def post_rest(client: TestClient, game_id: str, locks: dict[str, str] | None = None, team_id: str = TEAM):
    comparisons = client.get("/planning/criteria").json()["presets"][0]["comparisons"]
    return client.post(
        f"/season/{team_id}/games/{game_id}/rest", json={"comparisons": comparisons, "locks": locks or {}}
    )


def test_the_rest_route(tmp_path: Path, decisions: FakeDecisionsClient) -> None:
    client = make_client(tmp_path, 3, decisions)
    response = post_rest(client, GAME_OCT_23)

    assert response.status_code == 200
    body = response.json()
    assert body["lock_error"] is None
    assert body["error"] is None
    assert body["seconds"] == 0.002
    games = body["games"]
    assert games[0]["game_id"] == GAME_OCT_23
    assert [game["back_to_back"] for game in games] == [False, True, True]
    for game in games:
        assert 0 <= game["win_chance"] <= 1
        assert game["weight"] == pytest.approx(4 * game["win_chance"] * (1 - game["win_chance"]) + 0.5)
    assert body["settings"] == {"games": 3, "load_age": 33.0, "base_weight": 0.5, "min_rotation": 3, "max_rotation": 10}
    values = [player["value"] for player in body["players"]]
    assert values == sorted(values, reverse=True)
    assert any(player["load_managed"] for player in body["players"])
    # The fake plan has every player in every game: no rest, and the objective is the sum of all values times weights.
    assert all(player["plays"] == [True] * 3 for player in body["players"])
    assert body["back_to_back_rests"] == 0
    assert body["objective"] == pytest.approx(sum(values) * sum(game["weight"] for game in games))
    assert post_rest(client, GAME_OCT_23).json() == body
    assert len(decisions.calls["plays"]) == 1


def test_the_rest_route_sends_the_rules_of_the_next_games(tmp_path: Path, decisions: FakeDecisionsClient) -> None:
    client = make_client(tmp_path, 3, decisions)
    body = post_rest(client, GAME_OCT_23).json()

    sent = decisions.calls["plays"][0]
    weights = [game["weight"] for game in body["games"]]
    assert len(sent["variables"]) == 6 * 3
    constraints = sent["constraints"]
    # Games 0 to 2: 3 to 10 players. All 6 players are load-managed: 2 pairs each, because games 1 and 2 are second nights.
    assert constraints[:3] == [
        {"terms": {f"plays_{p}_{g}": 1 for p in range(6)}, "lower": 3, "upper": 10} for g in range(3)
    ]
    assert sum(len(c["terms"]) == 2 for c in constraints) == 6 * 2
    first = sent["maximize"]["plays_0_0"], sent["maximize"]["plays_0_2"]
    assert first[1] / first[0] == pytest.approx(weights[2] / weights[0])


def test_the_games_show_which_ones_are_a_second_night(tmp_path: Path, decisions: FakeDecisionsClient) -> None:
    client = make_client(tmp_path, 3, decisions)

    # 25 October, then 1 and 2 November: only the last game is a second night.
    games = post_rest(client, GAME_OCT_25).json()["games"]

    assert [game["date"] for game in games] == ["2023-10-25", "2023-11-01", "2023-11-02"]
    assert [game["back_to_back"] for game in games] == [False, False, True]


def test_the_horizon_is_shorter_near_the_end_of_the_season(tmp_path: Path, decisions: FakeDecisionsClient) -> None:
    client = make_client(tmp_path, 5, decisions)

    body = post_rest(client, GAME_NOV_1).json()

    assert [game["date"] for game in body["games"]] == ["2023-11-01", "2023-11-02"]
    assert body["error"] is None
    assert len(decisions.calls["plays"][0]["variables"]) == 6 * 2
    assert body["settings"]["games"] == 5


def test_a_lock_changes_the_request_and_the_cache_key(tmp_path: Path, decisions: FakeDecisionsClient) -> None:
    client = make_client(tmp_path, 3, decisions)
    free = post_rest(client, GAME_OCT_23).json()
    player = free["players"][0]["player_id"]

    locked = post_rest(client, GAME_OCT_23, {player: "out"}).json()

    assert len(decisions.calls["plays"]) == 2
    out = [c for c in decisions.calls["plays"][1]["constraints"] if c.get("upper") == 0]
    assert len(out) == 1
    assert locked["error"] is None
    assert post_rest(client, GAME_OCT_23).json() == free
    assert len(decisions.calls["plays"]) == 2


def test_a_problem_with_no_solution_gives_an_error_message(tmp_path: Path, decisions: FakeDecisionsClient) -> None:
    decisions.program_answers["plays"] = lambda _request: None
    client = make_client(tmp_path, 3, decisions)

    body = post_rest(client, GAME_OCT_23).json()

    assert body["error"].startswith("No rest plan meets the limits: only 6 players can play")
    assert body["objective"] is None
    assert body["seconds"] == 0.002


def test_the_rest_route_errors(tmp_path: Path, decisions: FakeDecisionsClient) -> None:
    client = make_client(tmp_path, 3, decisions)

    assert post_rest(client, "missing").status_code == 404
    # The game of another pair of teams: the opponent of the fixture team does not play it.
    assert post_rest(client, GAME_OCT_20_OF_OTHER_TEAM_PAIR, team_id="1610612740").status_code == 404
    assert post_rest(client, GAME_OCT_23, {"1": "x"}).status_code == 422


def chances_from_games_played(rows: list[dict]) -> list[list[float]]:
    """Give a home chance that reads the games played by both teams, so a leaked result would change it."""
    return [[0.3 + 0.1 * row["home_games_played"] + 0.05 * row["away_games_played"]] for row in rows]


def make_horizon_service(prepared: pd.DataFrame, team_games: pd.DataFrame) -> HorizonChanceService:
    ml = FakeMlClient()
    add_stub_model(ml, "game_result", ["home_games_played", "away_games_played"], {}, chances_from_games_played)
    with connect(TEST_DATABASE) as conn:
        write_table(conn, "games", prepared)
        write_table(conn, "team_games", team_games)
    return HorizonChanceService(SCHEMA, DataViewSettings(last_season=2021), TEST_DATABASE, ml)


def horizon_chances(*games: tuple[str, str, str, int, int]) -> tuple[float, ...]:
    """Return the chances of team 1 in its games on 22 and 23 October. They are games 1 and 2 of the list."""
    prepared, team_games = league(*games)
    service = make_horizon_service(prepared, team_games)
    ids = prepared.sort_values("game_date")["game_id"].tolist()
    return service.horizon_chances("1", ids[1:])


def test_the_horizon_chances_do_not_read_a_result_on_or_after_the_first_game() -> None:
    before = ("2021-10-20", "1", "2", 110, 100)
    first = ("2021-10-22", "1", "3", 100, 98)
    second = ("2021-10-23", "4", "1", 100, 90)

    chances = horizon_chances(before, first, second)
    changed = horizon_chances(before, ("2021-10-22", "1", "3", 60, 120), ("2021-10-23", "4", "1", 40, 120))

    assert changed == chances
    # The first game is at home: team 1 played 1 game before it, its opponent played none: 0.3 + 0.1.
    assert chances[0] == pytest.approx(0.4)
    # The second game is away: the home team 4 played 0 games, team 1 played 1: home chance 0.3 + 0.05.
    # The chance of team 1 is 1 minus the home chance. A leaked result of the first game would make it 0.6.
    assert chances[1] == pytest.approx(1 - 0.35)


def test_the_horizon_chances_for_an_unknown_game_raise() -> None:
    prepared, team_games = league(("2021-10-20", "1", "2", 110, 100))
    service = make_horizon_service(prepared, team_games)

    with pytest.raises(Exception, match="No game missing"):
        service.horizon_chances("1", ["missing"])
