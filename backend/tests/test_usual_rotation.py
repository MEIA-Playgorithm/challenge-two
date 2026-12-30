import pandas as pd
import pytest

from features.usual_rotation import add_plan_differences, usual_production

WEIGHTS = {"points": 1.0}


def test_the_10_players_with_most_minutes_are_scaled_to_240_minutes() -> None:
    players = [(20.0, 10.0)] * 10 + [(5.0, 100.0)]

    # The player with 5 minutes is not in the rotation: 240 x 100 / 200.
    assert usual_production(players) == pytest.approx(120.0)


def test_fewer_than_5_players_give_no_production() -> None:
    assert usual_production([(30.0, 10.0)] * 4) is None


def box_scores(game_id: str, team_id: str, points: dict[str, float]) -> list[dict]:
    return [
        {"game_id": game_id, "team_id": team_id, "player_id": player, "minutes": 24.0, "points": value}
        for player, value in points.items()
    ]


def test_only_what_is_known_before_the_game_counts() -> None:
    home = {f"h{i}": 10.0 for i in range(6)} | {"h_out": 40.0}
    away = {f"a{i}": 10.0 for i in range(5)}
    rows = []
    for game_id in ["g1", "g2"]:
        rows += box_scores(game_id, "H", home) + box_scores(game_id, "A", away)
    # In the game itself h0 does not play, and a new player scores a lot. Both are unknown before the game.
    rows += box_scores("g3", "H", {"h1": 10.0, "new": 90.0}) + box_scores("g3", "A", away)
    games = pd.DataFrame(
        {"game_id": ["g1", "g2", "g3"], "game_date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"])}
    ).assign(season_start=2023)
    features = games.tail(1).assign(home_team_id="H", away_team_id="A")
    injuries = pd.DataFrame(
        [{"game_id": "g3", "team_id": "H", "person_id": "h_out", "status": "Out"}],
    )

    result = add_plan_differences(features, pd.DataFrame(rows), games, injuries, WEIGHTS, min_games=2)

    # Home: h0 to h5 (h_out is Out), 60 points in 144 minutes. Away: 50 points in 120 minutes. The same rate.
    assert result["diff_plan"].iloc[0] == pytest.approx(0.0)
    # The recent production of h_out, who is missing.
    assert result["diff_missing"].iloc[0] == pytest.approx(40.0)
    everyone = add_plan_differences(features, pd.DataFrame(rows), games, injuries.iloc[:0], WEIGHTS, min_games=2)
    assert everyone["diff_plan"].iloc[0] == pytest.approx(240 * 100 / 168 - 100)
    # A player needs min_games games.
    early = add_plan_differences(features, pd.DataFrame(rows), games, injuries, WEIGHTS, min_games=3)
    assert pd.isna(early["diff_plan"].iloc[0])
