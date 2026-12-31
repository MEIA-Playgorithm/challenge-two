import pandas as pd
import pytest

from features.player_value import PlayerTotals, add_lineup_value, game_scores, lineup_value, player_value, value_before

STATS = [
    "field_goals_made",
    "field_goals_attempted",
    "free_throws_made",
    "free_throws_attempted",
    "rebounds_total",
    "steals",
    "assists",
    "blocks",
    "turnovers",
]


def row(game_id: str, team_id: str, player: str, points: float, plus_minus: float = 0.0) -> dict:
    stats = dict.fromkeys(STATS, 0.0)
    return {
        "game_id": game_id,
        "team_id": team_id,
        "player_id": player,
        "minutes": 30.0,
        "plus_minus": plus_minus,
        "points": points,
        **stats,
    }


def test_the_game_score_rewards_good_plays_and_punishes_bad_ones() -> None:
    games = pd.DataFrame([row("g", "H", "p", 2.0)])
    good = games.assign(field_goals_made=1.0, field_goals_attempted=1.0)
    bad = good.assign(field_goals_attempted=2.0, turnovers=1.0)

    assert game_scores(good).iloc[0] == pytest.approx(2 + 0.4 - 0.7)
    assert game_scores(bad).iloc[0] == pytest.approx(2 + 0.4 - 1.4 - 1)


def test_each_part_of_the_value_moves_it_up() -> None:
    base = PlayerTotals(games=40, minutes=1000, plus_minus=0, game_score=400)
    nobody = PlayerTotals()
    value = player_value(base, nobody)

    assert player_value(PlayerTotals(40, 1000, 100, 400), nobody) > value
    assert player_value(PlayerTotals(40, 1000, 0, 500), nobody) > value
    # The same minutes in fewer games: more minutes in each one.
    assert player_value(PlayerTotals(30, 1000, 0, 400), nobody) > value
    # A game of last season counts half.
    half = PlayerTotals(20, 500, 0, 200)
    assert player_value(nobody, base) == pytest.approx(player_value(half, nobody))


def test_the_value_of_a_team_is_the_mean_of_its_players_by_minutes() -> None:
    assert lineup_value([(48.0, 10.0)] * 5) == pytest.approx(10.0)
    assert lineup_value([(48.0, 10.0)] * 4 + [(48.0, 0.0)]) == pytest.approx(8.0)


def test_the_absence_of_a_star_lowers_the_value_and_later_games_change_nothing() -> None:
    games = pd.DataFrame(
        {
            "game_id": ["old", "g1", "g2", "after"],
            "game_date": pd.to_datetime(["2022-12-01", "2024-01-01", "2024-01-02", "2024-01-03"]),
            "season_start": [2022, 2023, 2023, 2023],
        }
    )
    rows = [
        row(game_id, team, f"{team}{number}", 40.0 if (team, number) == ("H", 0) else 10.0)
        for game_id in ("old", "g1")
        for team in ("H", "A")
        for number in range(6)
    ]
    # The game itself and a later game, with a very good player that nobody knows yet.
    rows += [row(game_id, "A", "new", 90.0, 50.0) for game_id in ("g2", "after")]
    player_games = pd.DataFrame(rows)
    features = games[games["game_id"] == "g2"].assign(home_team_id="H", away_team_id="A")
    report = pd.DataFrame([{"game_id": "g2", "team_id": "H", "person_id": "H0", "status": "Out"}])

    without = add_lineup_value(features, player_games, games, report)["diff_lineup_value"].iloc[0]
    everybody = add_lineup_value(features, player_games, games, report.iloc[:0])["diff_lineup_value"].iloc[0]

    assert without == pytest.approx(0.0)
    earlier = player_games.merge(games, on="game_id").query("game_id in ['old', 'g1']")
    star, other = (value_before(earlier[earlier["player_id"] == player], 2023) for player in ("H0", "H1"))
    # The app reads the value of 1 player in another way than the table. Both must agree.
    assert everybody == pytest.approx((star - other) / 6)
    assert everybody > 0
