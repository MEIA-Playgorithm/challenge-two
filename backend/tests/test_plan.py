from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai.decision.choice_program import build_choice_program, read_choice_values
from ai.decision.plan_service import build_limits, build_player, plan_gap, player_options, read_choices
from ai.decision.planning import GamePlan, PlanPlayer, PlayerMinutes, Starter
from ai.prediction.prediction import GamePlayer, PlayerPrediction
from config import load_decision_settings, load_minutes_settings, load_rotation_settings
from conftest import (
    CONFIG_FILE,
    FakeDecisionsClient,
    brute_force_linear_program,
    copy_fixture_with_absences,
    fixture_config_text,
    make_settings,
    trained_client,
)

TEAM = "1610612738"
LAST_GAME = "0022300048"
MINUTES = load_minutes_settings(CONFIG_FILE)
DECISION = load_decision_settings(CONFIG_FILE)
ROTATION = load_rotation_settings(CONFIG_FILE)
FIT = DECISION.off_position_fit


def game_player(**changes) -> GamePlayer:
    player = GamePlayer(
        player_id="p1",
        name="Player One",
        position="G",
        age=25.0,
        minutes=30.0,
        points=20.0,
        rebounds=5.0,
        assists=5.0,
        plus_minus_per_48=1.0,
        fatigue=50.0,
        days_since_last_game=3,
        form=0.0,
        availability=0.9,
        prediction=PlayerPrediction(points=20.0, rebounds=5.0, assists=5.0, source="model"),
        spread=None,
    )
    return replace(player, **changes)


def plan_player(**changes) -> PlanPlayer:
    player = PlanPlayer(
        player_id="p1",
        name="Player One",
        position="G",
        production=33.5,
        availability=1.0,
        closeness=1.0,
        predicted_minutes=30.0,
        value_per_minute=1.0,
        tired=False,
        can_start=True,
    )
    return replace(player, **changes)


def built(player: GamePlayer, lock: str | None = None) -> PlanPlayer:
    result = build_player(player, lock, ROTATION, DECISION, MINUTES, 0.5)
    assert result is not None
    return result


def names(options: list[dict]) -> list[str]:
    return [option["name"] for option in options]


def test_a_player_has_a_bench_option_and_play_and_start_options_for_each_minute() -> None:
    options = player_options(plan_player(), None, MINUTES, FIT)

    assert names(options)[0] == "bench"
    plays = [option for option in options if option["name"].startswith("play_")]
    starts = [option for option in options if option["name"].startswith("start_")]
    # A free player plays 8 to 36 minutes in steps of 4. A starter plays 20 to 36 minutes in each of the 3 slots.
    assert [option["uses"]["minutes"] for option in plays] == list(range(8, 37, 4))
    assert sorted({option["uses"]["minutes"] for option in starts}) == list(range(20, 37, 4))
    assert len(starts) == 3 * len(range(20, 37, 4))
    assert options[0] == {"name": "bench", "value": 0.0, "uses": {}}
    assert next(option for option in plays if option["name"] == "play_12") == {
        "name": "play_12",
        "value": 12.0,
        "uses": {"minutes": 12, "players": 1},
    }
    assert next(option for option in starts if option["name"] == "start_G_20")["uses"] == {
        "minutes": 20,
        "players": 1,
        "start_G": 1,
    }


def test_a_tired_player_plays_at_most_the_tired_cap() -> None:
    options = player_options(plan_player(tired=True), None, MINUTES, FIT)

    assert max(option["uses"].get("minutes", 0) for option in options) == MINUTES.max_tired


def test_a_starter_plays_at_least_the_starter_floor() -> None:
    options = player_options(plan_player(), None, MINUTES, FIT)

    assert min(o["uses"]["minutes"] for o in options if o["name"].startswith("start_")) == MINUTES.min_starter


def test_a_player_in_a_slot_off_position_counts_the_fit() -> None:
    options = {
        option["name"]: option for option in player_options(plan_player(value_per_minute=2.0), None, MINUTES, FIT)
    }

    assert options["start_G_20"]["value"] == pytest.approx(40.0)
    assert options["start_F_20"]["value"] == pytest.approx(40.0 * FIT)
    assert options["start_C_20"]["value"] == pytest.approx(40.0 * FIT)


def test_a_player_locked_out_has_only_the_bench() -> None:
    assert names(player_options(plan_player(can_start=False), "out", MINUTES, FIT)) == ["bench"]


def test_a_player_locked_as_a_starter_has_only_start_options() -> None:
    options = player_options(plan_player(), "starter", MINUTES, FIT)

    assert options
    assert all(name.startswith("start_") for name in names(options))


def test_a_player_who_cannot_start_has_no_start_option() -> None:
    options = player_options(plan_player(can_start=False), None, MINUTES, FIT)

    assert all(not name.startswith("start_") for name in names(options))
    assert "play_8" in names(options)


def test_a_starter_whose_cap_is_under_the_floor_has_no_option() -> None:
    settings = replace(MINUTES, min_starter=32)

    assert player_options(plan_player(tired=True), "starter", settings, FIT) == []


def test_the_player_data_comes_from_the_prediction_and_the_availability() -> None:
    player = built(game_player())

    # 20 points + 1.2 * 5 rebounds + 1.5 * 5 assists = 33.5, times 0.5 closeness and 0.9 to play, over 30 minutes.
    assert player.production == pytest.approx(33.5)
    assert player.closeness == 0.5
    assert player.value_per_minute == pytest.approx(33.5 * 0.5 * 0.9 / 30)
    assert player.predicted_minutes == 30.0
    assert not player.tired
    assert player.can_start


def test_a_player_is_tired_from_the_fatigue_or_with_no_rest_day() -> None:
    assert built(game_player(fatigue=100.0), None).tired
    assert built(game_player(days_since_last_game=1), None).tired
    assert not built(game_player(fatigue=99.0, days_since_last_game=2), None).tired


def test_a_doubtful_player_can_start_only_when_locked_as_a_starter() -> None:
    doubtful = game_player(availability=0.4)

    assert not built(doubtful, None).can_start
    assert built(doubtful, "starter").can_start
    assert not built(game_player(), "out").can_start


def test_a_player_with_no_prediction_or_no_earlier_game_is_left_out() -> None:
    assert build_player(game_player(prediction=None), None, ROTATION, DECISION, MINUTES, 1.0) is None
    assert build_player(game_player(days_since_last_game=None), None, ROTATION, DECISION, MINUTES, 1.0) is None
    assert build_player(game_player(minutes=None), None, ROTATION, DECISION, MINUTES, 1.0) is None


def test_the_limits_are_the_total_the_rotation_and_the_slots() -> None:
    assert build_limits(MINUTES) == [
        {"resource": "minutes", "lower": 240, "upper": 240},
        {"resource": "players", "lower": 8, "upper": 10},
        {"resource": "start_G", "lower": 2, "upper": 2},
        {"resource": "start_F", "lower": 2, "upper": 2},
        {"resource": "start_C", "lower": 1, "upper": 1},
    ]


def test_the_choices_give_the_starters_and_the_minutes() -> None:
    players = [plan_player(player_id=name) for name in ["a", "b", "c"]]

    starters, minutes = read_choices(players, {"a": "start_F_24", "b": "play_8", "c": "bench"})

    assert starters == [Starter("a", "F")]
    assert minutes == [PlayerMinutes("a", 24), PlayerMinutes("b", 8), PlayerMinutes("c", 0)]


def make_client(tmp_path: Path, total: int, decisions: FakeDecisionsClient | None = None) -> TestClient:
    # The fixture team has 6 players and they all had no rest day, so each one is tired.
    # min_rotation is 5 in decision.minutes, because the replace changes every match.
    config = tmp_path / "config.yaml"
    text = fixture_config_text().replace("total: 240", f"total: {total}")
    config.write_text(text.replace("min_rotation: 8", "min_rotation: 5"))
    return trained_client(make_settings(copy_fixture_with_absences(tmp_path), config), decisions)


@pytest.fixture
def decisions() -> FakeDecisionsClient:
    return FakeDecisionsClient()


@pytest.fixture
def season_client(tmp_path: Path, decisions: FakeDecisionsClient) -> TestClient:
    return make_client(tmp_path, 120, decisions)


def plan_path(game: str = LAST_GAME) -> str:
    return f"/season/{TEAM}/games/{game}/plan"


def test_the_plan_route(season_client: TestClient, decisions: FakeDecisionsClient) -> None:
    response = season_client.post(plan_path(), json={"locks": {}})

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"lock_error", "error", "players", "plan", "genetic_algorithm", "gap", "weights", "limits"}
    assert body["lock_error"] is None
    assert body["error"] is None
    assert body["limits"]["total"] == 120
    assert body["limits"]["min_rotation"] == 5
    players = body["players"]
    assert len(players) == 6
    assert set(players[0]) == {
        "player_id",
        "name",
        "position",
        "production",
        "availability",
        "closeness",
        "predicted_minutes",
        "value_per_minute",
        "tired",
        "can_start",
    }
    values = [player["value_per_minute"] for player in players]
    assert values == sorted(values, reverse=True)
    # The plan in use is the exact plan of the linear program. The genetic algorithm solves the same problem.
    for plan, method in ((body["plan"], "linear_program"), (body["genetic_algorithm"], "genetic_algorithm")):
        assert set(plan) == {"method", "starters", "minutes", "objective", "feasible", "seconds", "history"}
        assert plan["method"] == method
        assert plan["feasible"]
        assert plan["seconds"] == 0.002
        # The scripted answers start the first 5 players of the request in the slots G, G, F, F and C.
        assert [starter["player_id"] for starter in plan["starters"]] == [p["player_id"] for p in players[:5]]
        assert [starter["slot"] for starter in plan["starters"]] == ["G", "G", "F", "F", "C"]
        assert [item["player_id"] for item in plan["minutes"]] == [player["player_id"] for player in players]
        assert [item["minutes"] for item in plan["minutes"]] == [20] * 5 + [0]
    assert body["plan"]["history"] == []
    assert body["genetic_algorithm"]["history"] == [body["genetic_algorithm"]["objective"]]
    assert body["plan"]["objective"] == pytest.approx(body["genetic_algorithm"]["objective"])
    assert body["gap"] == pytest.approx(0.0)
    # The fake AHP gives equal weights to the 5 criteria.
    assert body["weights"] == {"weights": [0.2] * 5, "consistency_ratio": 0.0, "consistent": True}
    assert len(decisions.requests) == 1
    assert len(decisions.calls["pick"]) == 1


def test_the_plan_route_sends_the_items_the_limits_and_the_settings(
    season_client: TestClient, decisions: FakeDecisionsClient
) -> None:
    body = season_client.post(plan_path(), json={"locks": {}}).json()

    sent = decisions.requests[0]
    assert sent["settings"] == {
        "population": 100,
        "generations": 300,
        "tournament": 3,
        "elites": 2,
        "mutation_rate": 0.05,
        "penalty": 1000,
        "seed": 42,
    }
    assert [limit["resource"] for limit in sent["limits"]] == ["minutes", "players", "start_G", "start_F", "start_C"]
    assert sent["limits"][0]["lower"] == sent["limits"][0]["upper"] == 120
    assert [item["name"] for item in sent["items"]] == [player["player_id"] for player in body["players"]]
    # The 6 players are tired: no play option above 28 minutes.
    minutes = {option["uses"].get("minutes", 0) for item in sent["items"] for option in item["options"]}
    assert max(minutes) == 28


def test_a_lock_is_sent_as_the_options_of_the_player(season_client: TestClient, decisions: FakeDecisionsClient) -> None:
    players = season_client.post(plan_path(), json={"locks": {}}).json()["players"]
    out, starter = players[-1]["player_id"], players[0]["player_id"]

    body = season_client.post(plan_path(), json={"locks": {out: "out", starter: "starter"}}).json()

    assert body["lock_error"] is None
    options = {item["name"]: names(item["options"]) for item in decisions.requests[-1]["items"]}
    assert options[out] == ["bench"]
    assert all(name.startswith("start_") for name in options[starter])
    assert next(item for item in body["plan"]["minutes"] if item["player_id"] == out)["minutes"] == 0
    assert next(item for item in body["players"] if item["player_id"] == out)["can_start"] is False


def test_an_infeasible_answer_is_a_plan_with_feasible_false(
    season_client: TestClient, decisions: FakeDecisionsClient
) -> None:
    decisions.answer = lambda request: {
        "choices": {item["name"]: "bench" for item in request["items"]},
        "objective": 0.0,
        "feasible": False,
        "history": [-50.0, -40.0],
        "seconds": 0.1,
    }

    body = season_client.post(plan_path(), json={"locks": {}}).json()

    assert body["lock_error"] is None
    genetic = body["genetic_algorithm"]
    assert genetic["feasible"] is False
    assert genetic["starters"] == []
    assert genetic["history"] == [-50.0, -40.0]
    # The exact plan still meets the limits, and a genetic plan that breaks a limit has no gap.
    assert body["plan"]["feasible"] is True
    assert body["gap"] is None


def test_impossible_locks_give_a_lock_error_and_no_plan(
    season_client: TestClient, decisions: FakeDecisionsClient
) -> None:
    players = season_client.post(plan_path(), json={"locks": {}}).json()["players"]
    ids = [player["player_id"] for player in players]
    decisions.requests.clear()
    decisions.calls.clear()

    too_many = season_client.post(plan_path(), json={"locks": dict.fromkeys(ids, "starter")}).json()
    too_few = season_client.post(plan_path(), json={"locks": dict.fromkeys(ids[:2], "out")}).json()
    unknown = season_client.post(plan_path(), json={"locks": {"nobody": "starter"}}).json()

    assert "Too many starters locked: 6" in too_many["lock_error"]
    assert "Only 4 players are available" in too_few["lock_error"]
    assert "nobody" in unknown["lock_error"]
    for body in (too_many, too_few, unknown):
        assert body["plan"] is None
        assert body["genetic_algorithm"] is None
        assert body["limits"]["step"] == 4
    assert decisions.requests == []
    assert "pick" not in decisions.calls


def test_a_game_with_too_few_players_to_start_gives_a_lock_error(tmp_path: Path) -> None:
    decisions = FakeDecisionsClient()
    config = tmp_path / "config.yaml"
    config.write_text(
        fixture_config_text().replace("min_rotation: 8", "min_rotation: 5").replace("threshold: 0.5", "threshold: 1.1")
    )
    client = trained_client(make_settings(copy_fixture_with_absences(tmp_path), config), decisions)

    body = client.post(plan_path(), json={"locks": {}}).json()

    assert body["plan"] is None
    assert "No starting five fits" in body["lock_error"]
    assert decisions.requests == []


def test_the_plan_route_errors(season_client: TestClient) -> None:
    assert season_client.post(plan_path("missing"), json={"locks": {}}).status_code == 404
    assert season_client.post(plan_path(), json={"locks": {"1": "x"}}).status_code == 422
    assert season_client.post(plan_path(), json={}).status_code == 422


def test_the_linear_program_has_one_choice_for_each_item_and_a_constraint_for_each_limit() -> None:
    items = [
        {
            "name": "a",
            "options": [
                {"name": "bench", "value": 0.0, "uses": {}},
                {"name": "play_8", "value": 2.0, "uses": {"minutes": 8, "players": 1}},
            ],
        },
        {
            "name": "b",
            "options": [
                {"name": "bench", "value": 0.0, "uses": {}},
                {"name": "play_8", "value": 1.0, "uses": {"minutes": 8, "players": 1}},
            ],
        },
    ]
    limits = [{"resource": "minutes", "lower": 8, "upper": 8}, {"resource": "players", "upper": 1}]

    program = build_choice_program(items, limits)

    assert program["variables"] == ["pick|a|bench", "pick|a|play_8", "pick|b|bench", "pick|b|play_8"]
    assert program["maximize"] == {"pick|a|play_8": 2.0, "pick|b|play_8": 1.0}
    assert program["constraints"] == [
        {"terms": {"pick|a|bench": 1, "pick|a|play_8": 1}, "lower": 1, "upper": 1},
        {"terms": {"pick|b|bench": 1, "pick|b|play_8": 1}, "lower": 1, "upper": 1},
        {"terms": {"pick|a|play_8": 8, "pick|b|play_8": 8}, "lower": 8, "upper": 8},
        {"terms": {"pick|a|play_8": 1, "pick|b|play_8": 1}, "upper": 1},
    ]
    answer = brute_force_linear_program(**program)
    assert answer["objective"] == 2.0
    assert read_choice_values(answer["values"]) == {"a": "play_8", "b": "bench"}


def test_the_gap_compares_the_genetic_plan_with_the_exact_plan() -> None:
    def game_plan(objective: float, feasible: bool = True) -> GamePlan:
        return GamePlan("x", (), (), objective, feasible, 0.0, ())

    assert plan_gap(game_plan(100.0), game_plan(90.0)) == pytest.approx(0.1)
    assert plan_gap(game_plan(100.0), game_plan(100.0)) == 0.0
    assert plan_gap(game_plan(100.0), game_plan(80.0, feasible=False)) is None
    assert plan_gap(None, game_plan(80.0)) is None


def test_the_coach_profile_changes_the_values(season_client: TestClient, decisions: FakeDecisionsClient) -> None:
    rest_stars = [[1, 0.2], [5, 1]]
    body = season_client.post(plan_path(), json={"locks": {}}).json()
    assert decisions.calls["ahp"][-1]["comparisons"] == DECISION.presets[0].comparisons

    response = season_client.post(plan_path(), json={"comparisons": rest_stars, "locks": {}})

    # The ranking has 5 criteria, so a 2 x 2 matrix is refused.
    assert response.status_code == 422
    closeness = [player["closeness"] for player in body["players"]]
    assert all(0 < value <= 1 for value in closeness)


def test_an_infeasible_linear_program_gives_an_error_and_no_plan(
    season_client: TestClient, decisions: FakeDecisionsClient
) -> None:
    decisions.program_answers["pick"] = lambda _request: None

    body = season_client.post(plan_path(), json={"locks": {}}).json()

    assert body["lock_error"] is None
    assert body["plan"] is None
    assert "infeasible" in body["error"]
    assert body["genetic_algorithm"] is not None
