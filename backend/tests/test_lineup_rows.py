import pandas as pd

from ai.training.lineups import indicator_rows, starter_rows


def test_accepts_exactly_five_distinct_players_and_counts_rejected_games() -> None:
    games = pd.DataFrame(
        [
            {
                "game_id": game,
                "home_team_id": "h",
                "away_team_id": "a",
                "season_start": 2024,
                "home_score": 100,
                "away_score": 90,
            }
            for game in ["ok", "duplicate", "missing", "overlap"]
        ]
    )
    players = []
    for game in games.game_id:
        for team in ["h", "a"]:
            ids = [f"{team}{i}" for i in range(5)]
            if game == "duplicate" and team == "h":
                ids[-1] = ids[0]
            if game == "missing" and team == "a":
                ids.pop()
            if game == "overlap" and team == "a":
                ids[0] = "h0"
            players.extend(
                {"game_id": game, "team_id": team, "player_id": player, "starting_position": "G"} for player in ids
            )
    accepted, rejected = starter_rows(games, pd.DataFrame(players))
    assert accepted.game_id.tolist() == ["ok"]
    assert len(rejected) == 3
    row = indicator_rows(accepted, quintets=True)[0]
    assert row["player:h0"] == 1
    assert row["player:a0"] == -1
    assert row["five:h0|h1|h2|h3|h4"] == 1
    assert row["five:a0|a1|a2|a3|a4"] == -1
