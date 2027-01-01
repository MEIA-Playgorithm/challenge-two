from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient

from ai.decision.plan_problem import (
    build_limits,
    build_player,
    player_cap,
    player_options,
    read_choices,
    smallest_rotation,
    with_margin_edge,
)
from ai.decision.plan_score_service import plan_change, plan_win_chance
from ai.decision.planning import PlanPlayer, PlanRequest, PlanResult, PlayerMinutes, Starter
from ai.prediction.prediction import GamePlayer, PlayerPrediction
from config import load_decision_settings, load_minutes_settings, load_rotation_settings
from conftest import (
    CONFIG_FILE,
    FakeDecisionsClient,
    copy_fixture_with_absences,
    fixture_config_text,
    make_settings,
    trained_client,
)

if TYPE_CHECKING:
    from fastapi import FastAPI

TEAM = "1610612738"
LAST_GAME = "0022300048"
MINUTES = load_minutes_settings(CONFIG_FILE)
DECISION = load_decision_settings(CONFIG_FILE)
WEIGHTS = load_rotation_settings(CONFIG_FILE).weights
FIT = DECISION.off_position_fit
COST = DECISION.minutes_change_cost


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
        fatigue=150.0,
        days_since_last_game=3,
        form=0.0,
        status=None,
        status_reason=None,
        cutoff=date(2023, 12, 31),
        missed_games=0,
        availability=1.0,
        prediction=PlayerPrediction(points=20.0, rebounds=5.0, assists=5.0, source="model"),
        spread=None,
        minutes_prediction=None,
        ranges=None,
        # 20 points + 1.2 * 5 rebounds + 1.5 * 5 assists = 33.5, over 30 minutes.
        value_per_minute=33.5 / 30,
        role=None,
    )
    return replace(player, **changes)


def plan_player(**changes) -> PlanPlayer:
    player = PlanPlayer(
        player_id="p1",
        name="Player One",
        position="G",
        production=33.5,
        availability=1.0,
        predicted_minutes=30.0,
        value_per_minute=1.0,
        tired=False,
        can_start=True,
    )
    return replace(player, **changes)


def options_of(player: PlanPlayer, lock: str | None = None) -> dict[str, dict]:
    cap = player_cap(player, {}, MINUTES)
    return {option["name"]: option for option in player_options(player, lock, cap, MINUTES, DECISION)}


def test_a_player_has_a_bench_option_and_play_and_start_options_for_each_minute() -> None:
    options = options_of(plan_player())

    # A free player plays 8 to 36 minutes in steps of 4. A starter plays 20 to 36 minutes in each of the 3 slots.
    plays = [option["uses"]["minutes"] for name, option in options.items() if name.startswith("play_")]
    assert plays == list(range(8, 37, 4))
    assert len([name for name in options if name.startswith("start_")]) == 3 * len(range(20, 37, 4))
    assert options["start_G_20"]["uses"] == {"minutes": 20, "players": 1, "start_G": 1}


def test_an_option_loses_value_as_the_minutes_move_away_from_the_predicted_minutes() -> None:
    player = plan_player(value_per_minute=2.0, predicted_minutes=30.0)
    options = options_of(player)
    bonus = DECISION.starter_bonus * player.production

    assert options["bench"]["value"] == pytest.approx(-COST * 30**2)
    assert options["play_28"]["value"] == pytest.approx(56.0 - COST * 2**2)
    assert options["start_G_20"]["value"] == pytest.approx(40.0 + bonus - COST * 10**2)
    assert options["start_F_20"]["value"] == pytest.approx(40.0 * FIT + bonus - COST * 10**2)


def test_a_better_player_gains_more_from_starting() -> None:
    star, other = plan_player(production=40.0), plan_player(production=10.0)

    def gain(player: PlanPlayer) -> float:
        options = options_of(player)
        return options[f"start_{player.position}_24"]["value"] - options["play_24"]["value"]

    assert gain(star) == pytest.approx(40.0 * DECISION.starter_bonus)
    assert gain(star) > gain(other) > 0


def test_the_starting_five_coefficient_counts_only_for_a_starter() -> None:
    known, unknown = options_of(plan_player(lineup_coefficient=-2.5)), options_of(plan_player())

    # A player with no coefficient counts 0.
    assert known["start_G_24"]["value"] == pytest.approx(unknown["start_G_24"]["value"] - 2.5 * DECISION.lineup_weight)
    assert known["play_24"] == unknown["play_24"]


def test_the_cap_is_the_tired_rule_or_the_coach_cap() -> None:
    assert player_cap(plan_player(), {}, MINUTES) == MINUTES.max_player
    assert player_cap(plan_player(tired=True), {}, MINUTES) == MINUTES.max_tired
    assert player_cap(plan_player(), {"p1": 22}, MINUTES) == 20


def test_the_locks_choose_the_options() -> None:
    # A player who is out has no cost.
    assert options_of(plan_player(), "out") == {"bench": {"name": "bench", "value": 0.0, "uses": {}}}
    assert all(name.startswith("start_") for name in options_of(plan_player(), "starter"))


def test_the_player_data_uses_the_predicted_minutes_and_the_priorities() -> None:
    player = build_player(game_player(), None, WEIGHTS)

    assert player is not None
    assert player.value_per_minute == pytest.approx(33.5 / 30)
    assert (player.predicted_minutes, player.tired, player.can_start) == (30.0, False, True)
    points_only = build_player(game_player(), None, {"points": 3.0, "rebounds_total": 0.0, "assists": 0.0})
    assert points_only is not None
    assert points_only.production == 60.0
    assert build_player(game_player(prediction=None), None, WEIGHTS) is None
    assert build_player(game_player(days_since_last_game=None), None, WEIGHTS) is None


def test_only_a_player_who_played_the_day_before_is_tired() -> None:
    tired = build_player(game_player(days_since_last_game=1), None, WEIGHTS)

    assert tired is not None
    assert tired.tired


def test_the_limits_are_the_total_the_rotation_and_the_slots() -> None:
    assert build_limits(10, MINUTES) == [
        {"resource": "minutes", "lower": 240, "upper": 240},
        {"resource": "players", "lower": 5, "upper": 10},
        {"resource": "start_G", "lower": 2, "upper": 2},
        {"resource": "start_F", "lower": 2, "upper": 2},
        {"resource": "start_C", "lower": 1, "upper": 1},
    ]


def test_the_choices_give_the_starters_and_the_minutes_of_the_players_who_play() -> None:
    players = [plan_player(player_id=name) for name in ["a", "b", "c"]]

    starters, minutes = read_choices(players, {"a": "start_F_24", "b": "play_8", "c": "bench"})

    assert starters == [Starter("a", "F")]
    assert minutes == [PlayerMinutes("a", 24), PlayerMinutes("b", 8)]


def test_the_smallest_rotation_fills_240_minutes_with_the_caps() -> None:
    players = [plan_player(player_id=str(i), tired=True) for i in range(10)]

    # 32 minutes each: 8 players give 256, 7 give 224.
    assert smallest_rotation(players, PlanRequest(), MINUTES) == 8
    assert smallest_rotation(players[:7], PlanRequest(), MINUTES) is None


def make_client(tmp_path: Path, decisions: FakeDecisionsClient | None = None) -> TestClient:
    # The fixture team has 6 players and they all had no rest day, so each one is tired: the total is 120.
    config = tmp_path / "config.yaml"
    config.write_text(fixture_config_text().replace("total: 240", "total: 120"))
    return trained_client(make_settings(copy_fixture_with_absences(tmp_path), config), decisions)


@pytest.fixture
def decisions() -> FakeDecisionsClient:
    return FakeDecisionsClient()


@pytest.fixture
def season_client(tmp_path: Path, decisions: FakeDecisionsClient) -> TestClient:
    return make_client(tmp_path, decisions)


def plan_path(game: str = LAST_GAME) -> str:
    return f"/season/{TEAM}/games/{game}/plan"


def test_the_plan_route(season_client: TestClient, decisions: FakeDecisionsClient) -> None:
    response = season_client.post(plan_path(), json={})

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"lock_error", "model_versions", "players", "plan", "limits", "rule_plans"}
    assert body["model_versions"] == {"player_performance": 1}
    assert body["lock_error"] is None
    assert body["limits"]["max_rotation"] == 10
    plan = body["plan"]
    assert set(plan) == {"starters", "minutes", "objective", "feasible", "seconds", "history"}
    assert [starter["slot"] for starter in plan["starters"]] == ["G", "G", "F", "F", "C"]
    assert all(item["minutes"] > 0 for item in plan["minutes"])
    assert [rule["name"] for rule in body["rule_plans"]] == [
        "Best 5 play most",
        "Equal minutes",
        "Predicted minutes",
    ]
    assert len(decisions.requests) == 1


def test_a_player_who_is_out_does_not_play_unless_the_coach_starts_him(
    season_client: TestClient, decisions: FakeDecisionsClient
) -> None:
    # The fixture injury report has player 380 as Out for this game.
    season_client.post(plan_path(), json={})
    season_client.post(plan_path(), json={"locks": {"380": "starter"}})

    first, second = ({item["name"]: item["options"] for item in sent["items"]} for sent in decisions.requests)
    assert [option["name"] for option in first["380"]] == ["bench"]
    assert all(option["name"].startswith("start_") for option in second["380"])


def test_the_coach_adds_a_player_of_another_team(season_client: TestClient, decisions: FakeDecisionsClient) -> None:
    state = cast("FastAPI", season_client.app).state
    service = state.game_players_service
    own = service.players(TEAM, LAST_GAME)
    theirs = service.players(service.opponent_id(TEAM, LAST_GAME), LAST_GAME)
    newcomer = next(p.player_id for p in theirs.players if p.prediction and p.availability)
    assert newcomer not in {p.player_id for p in own.players}

    body = season_client.post(plan_path(), json={"locks": {newcomer: "in"}}).json()
    assert newcomer in {player["player_id"] for player in body["players"]}
    assert newcomer in {item["name"] for item in decisions.requests[-1]["items"]}

    joined = service.players(TEAM, LAST_GAME, (newcomer, "nobody"))
    assert {p.player_id for p in joined.players if p.joined} == {newcomer}
    assert len(joined.players) == len(own.players) + 1
    # He does not miss games of a team that he just joined.
    assert next(p for p in joined.players if p.joined).availability == 1.0
    # A player of the team and a player who is taken out are never new.
    assert not any(p.joined for p in service.players(TEAM, LAST_GAME, (own.players[0].player_id,)).players)
    out = season_client.post(plan_path(), json={"locks": {newcomer: "out"}}).json()
    assert newcomer not in {player["player_id"] for player in out["players"]}


def test_a_player_with_a_cap_of_0_rests_at_no_cost(season_client: TestClient, decisions: FakeDecisionsClient) -> None:
    players = season_client.post(plan_path(), json={}).json()["players"]
    resting = next(player["player_id"] for player in players if player["player_id"] != "380")

    # Player 380 is Out for this game, so his lock keeps enough players.
    body = {"locks": {"380": "starter"}, "caps": {resting: 0}}
    season_client.post(plan_path(), json=body)

    items = {item["name"]: item["options"] for item in decisions.requests[-1]["items"]}
    assert items[resting] == [{"name": "bench", "value": 0.0, "uses": {}}]


def test_an_infeasible_answer_is_a_lock_error_with_no_plan(
    season_client: TestClient, decisions: FakeDecisionsClient
) -> None:
    decisions.answer = lambda _request: {"choices": {}, "value": 0.0, "feasible": False, "history": []}

    body = season_client.post(plan_path(), json={}).json()

    assert "no plan" in body["lock_error"]
    assert body["plan"] is None
    assert body["rule_plans"] == []


def test_impossible_locks_give_a_lock_error(season_client: TestClient, decisions: FakeDecisionsClient) -> None:
    players = season_client.post(plan_path(), json={}).json()["players"]
    ids = [player["player_id"] for player in players]
    decisions.requests.clear()

    requests = [
        {"locks": dict.fromkeys(ids, "starter")},
        {"locks": dict.fromkeys(ids[:2], "out")},
        {"locks": {"nobody": "starter"}},
        {"caps": dict.fromkeys(ids, 20)},
    ]

    errors = [season_client.post(plan_path(), json=request).json()["lock_error"] for request in requests]
    assert "Too many starters locked: 6" in errors[0]
    assert "Only 3 players are available" in errors[1]
    assert "nobody" in errors[2]
    assert "cannot fill 120 minutes" in errors[3]
    assert decisions.requests == []


def test_the_plan_route_errors(season_client: TestClient) -> None:
    assert season_client.post(plan_path("missing"), json={}).status_code == 404
    assert season_client.post(plan_path(), json={"locks": {"1": "x"}}).status_code == 422
    assert season_client.post(plan_path(), json={"max_rotation": 4}).status_code == 422
    assert season_client.post(plan_path(), json={"max_rotation": 13}).status_code == 422


def test_the_win_chance_of_a_plan_moves_the_margin_by_the_value_of_its_players(
    season_client: TestClient,
) -> None:
    body = season_client.post(f"{plan_path()}/win-chance", json={}).json()

    assert set(body) == {"request", "result", "production_change", "margin_change", "win_probability"}
    assert body["request"]["profile"] == "balanced"
    # The fake model has the coefficient 0.5 for every feature.
    state = cast("FastAPI", season_client.app).state
    players = state.game_players_service.players(TEAM, LAST_GAME)
    change = plan_change(players, state.plan_service.plan_with(players, PlanRequest()))
    assert change is not None
    assert body["margin_change"] == pytest.approx(0.5 * change.value, abs=0.01)
    assert 0.0 <= body["win_probability"] <= 1.0
    # The priorities do not change the production of the same minutes.
    scoring = season_client.post(f"{plan_path()}/win-chance", json={"profile": "scoring"}).json()
    assert scoring["production_change"] == body["production_change"]

    none = season_client.post(f"{plan_path()}/win-chance", json={"locks": {"nobody": "starter"}}).json()
    assert (none["production_change"], none["win_probability"]) == (0.0, None)


def with_minutes(result: PlanResult, minutes: dict[str, int]) -> PlanResult:
    assert result.plan is not None
    planned = tuple(PlayerMinutes(player_id, given) for player_id, given in minutes.items() if given)
    return replace(result, plan=replace(result.plan, minutes=planned))


def test_the_plan_score_does_not_depend_on_how_good_the_whole_team_is() -> None:
    players = [
        plan_player(player_id="star", margin_value=6.0, predicted_minutes=36.0),
        plan_player(player_id="usual", margin_value=1.0, predicted_minutes=24.0),
        plan_player(player_id="hurt", margin_value=9.0, predicted_minutes=30.0),
    ]
    weaker = [replace(player, margin_value=player.margin_value - 15.0) for player in players]

    ours, theirs = (with_margin_edge(team, {"hurt": "out"}) for team in (players, weaker))

    # The mean is (36 x 6 + 24 x 1) / 60 = 4, without the player who is out.
    assert [player.margin_edge for player in ours] == [2.0, -3.0, 5.0]
    assert [player.margin_edge for player in theirs] == pytest.approx([2.0, -3.0, 5.0])
    margin = DECISION.margin_weight * 2.0 * 36 / 240
    assert options_of(ours[0])["play_36"]["value"] == pytest.approx(36.0 + margin)


def test_more_minutes_for_a_better_player_never_lower_the_win_chance(season_client: TestClient) -> None:
    state = cast("FastAPI", season_client.app).state
    players = state.game_players_service.players(TEAM, LAST_GAME)
    result = state.plan_service.plan_with(players, PlanRequest())
    model = state.model_repository.active_model("game_result")
    planned = {item.player_id: item.minutes for item in result.plan.minutes}
    first, second = list(planned)[:2]

    def chance(gap: float, moved: int) -> float:
        """Give the first player this many minutes of the second one, and a value this much above his."""
        rated = tuple(replace(p, margin_value=gap if p.player_id == first else 0.0) for p in result.players)
        minutes = {**planned, first: planned[first] + moved, second: planned[second] - moved}
        change = plan_change(players, with_minutes(replace(result, players=rated), minutes))
        assert change is not None
        return plan_win_chance(model, 0.0, change)

    # The weight of the fake model is above 0, like the one of the real model.
    assert chance(5.0, 4) > chance(5.0, 0)
    assert chance(0.0, 4) == pytest.approx(chance(0.0, 0))
    assert chance(-5.0, 4) < chance(-5.0, 0)


def test_a_player_costs_the_difference_to_the_ones_who_take_his_minutes(season_client: TestClient) -> None:
    state = cast("FastAPI", season_client.app).state
    players = state.game_players_service.players(TEAM, LAST_GAME)
    result = state.plan_service.plan_with(players, PlanRequest())
    planned = {item.player_id: item.minutes for item in result.plan.minutes}
    star, bench = list(planned)[:2]
    values = {player.player_id: player.margin_value for player in result.players}

    without = {**planned, star: 0, bench: planned[bench] + planned[star]}
    before, after = plan_change(players, result), plan_change(players, with_minutes(result, without))

    assert before is not None
    assert after is not None
    assert after.value - before.value == pytest.approx(planned[star] * (values[bench] - values[star]) / 240)


def test_the_model_expects_only_the_players_that_the_app_counts_on(season_client: TestClient) -> None:
    state = cast("FastAPI", season_client.app).state
    players = state.game_players_service.players(TEAM, LAST_GAME)
    result = state.plan_service.plan_with(players, PlanRequest())
    star = next(p for p in players.players if p.player_id == result.plan.minutes[0].player_id)

    def value(availability: float, *, joined: bool = False, play_chance: float = 0.9) -> float:
        # 1 player more than the list, so 5 are left when he does not count.
        extra = replace(star, player_id="star", margin_value=30.0, availability=availability, joined=joined)
        extra = replace(extra, play_chance=play_chance)
        change = plan_change(replace(players, players=[*players.players, extra]), result)
        assert change is not None
        return change.value

    # The same plan without him loses more when the model expects him. A player that the coach adds is not expected.
    assert value(1.0) < value(0.0)
    assert value(1.0, joined=True) == value(0.0)
    # The model does not count a player who only fills a short squad, so the plan does not lose him.
    assert value(1.0, play_chance=0.5) == value(0.0)


def test_the_checks_run_the_search_10_times(season_client: TestClient, decisions: FakeDecisionsClient) -> None:
    body = season_client.post(f"{plan_path()}/checks", json={}).json()

    assert body["runs"]["feasible_share"] == 1.0
    assert len(decisions.requests) == 11
    orders = {tuple(item["name"] for item in sent["items"]) for sent in decisions.requests}
    assert len(orders) > 1


def test_the_game_read_route(season_client: TestClient) -> None:
    body = season_client.get(f"/season/{TEAM}/games/{LAST_GAME}/game-read").json()

    assert set(body) == {
        "game_id",
        "win",
        "availability",
        "team_line",
        "reasons",
        "pairs",
        "priorities",
        "options",
        "smallest_rotation",
    }
    assert [option["name"] for option in body["options"]] == [
        "matchup",
        "balanced",
        "scoring",
        "rebounding",
        "playmaking",
    ]
    assert body["team_line"]["them"]["points"] > 0
    assert body["priorities"]["name"] == "matchup"


def test_a_new_active_version_of_the_players_model_is_used_at_once(tmp_path: Path) -> None:
    # The players of a game are kept for each model version, so a new active version must give a new answer.
    client = make_client(tmp_path)
    url = f"/season/{TEAM}/games/{LAST_GAME}/players"
    first = client.get(url).json()["model_versions"]["player_performance"]
    new = client.post("/training/models/player_performance").json()["version"]
    assert client.post(f"/training/models/player_performance/versions/{new}/activate").status_code == 200

    assert new != first
    assert client.get(url).json()["model_versions"]["player_performance"] == new
