import pandas as pd
import pytest

from study_missing_players import NEW, missing_differences


def test_only_the_missing_players_of_earlier_games_count() -> None:
    days = pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"])
    games = pd.DataFrame({"game_id": ["g1", "g2", "g3"], "game_date": days, "season_start": 2023})
    games = games.assign(home_team_id="H", away_team_id="A")
    points = {"H": {"star": 30.0, "h1": 10.0}, "A": {"a1": 20.0, "a2": 12.0}}
    minutes = {"star": 36.0, "h1": 20.0, "a1": 30.0, "a2": 25.0}
    box_scores = pd.DataFrame(
        [
            {"game_id": game, "team_id": team, "player_id": player, "minutes": minutes[player], "points": value}
            # In g3 the star scores 90, which nobody knows before the game.
            for game, factor in (("g1", 1.0), ("g2", 1.0), ("g3", 3.0))
            for team, players in points.items()
            for player, value in ((player, value * factor) for player, value in players.items())
        ]
    )
    reports = pd.DataFrame(
        [
            {"game_id": "g3", "team_id": "H", "person_id": "star", "status": "Out"},
            {"game_id": "g3", "team_id": "A", "person_id": "a2", "status": "Doubtful"},
            {"game_id": "g3", "team_id": "A", "person_id": "a1", "status": "Questionable"},
        ]
    )

    rows = missing_differences(games, box_scores, reports, {"points": 1.0}, 2).set_index("game_id")

    # The star of the home team (30) and the second player of the away team (12) are out.
    assert rows.loc["g3", NEW] == pytest.approx(18.0)
    assert rows.loc["g3", "star"] == 1
    assert rows.loc["g2", NEW] == 0
    # A player needs min_games games.
    early = missing_differences(games, box_scores, reports, {"points": 1.0}, 3).set_index("game_id")
    assert early.loc["g3", NEW] == 0
