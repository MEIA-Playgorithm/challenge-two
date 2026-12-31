"""The decayed averages of a player, and the minutes that the missing team mates leave to him."""

import numpy as np
import pandas as pd
import pytest

from conftest import SCHEMA
from features.player_features import (
    DecayedAverages,
    TeamMate,
    build_player_features,
    minutes_scale,
    read_team_mates,
    usual_minutes,
)

STATS = SCHEMA.player_decayed
POINTS = STATS.index("points")


def games_of(points: list[float], minutes: float = 30.0) -> pd.DataFrame:
    box_score = {
        "game_id": "g",
        "team_id": "t",
        "season_start": 2023,
        "starting_position": "G",
        "free_throws_attempted": 2.0,
    }
    return pd.DataFrame([{**box_score, **dict.fromkeys(STATS, minutes), "points": value} for value in points])


def test_a_game_loses_half_of_its_weight_after_the_number_of_games_of_the_decay() -> None:
    # 3 games after the first one, its weight is a half: (0.5 x 10 + 1 x 40 + ...) over the sum of the weights.
    averages = DecayedAverages.of_games(games_of([10.0, 0.0, 0.0, 40.0]), SCHEMA)
    weights = [0.5 ** (age / 3) for age in (3, 2, 1, 0)]

    assert weights[0] == 0.5
    assert averages[SCHEMA.player_decays.index(3), POINTS] == pytest.approx((5 + 40) / sum(weights))


def test_the_averages_of_the_table_and_of_the_app_are_the_same_with_a_missing_stat() -> None:
    games = games_of([10.0, np.nan, 25.0, 3.0, 18.0])
    table = DecayedAverages(SCHEMA)
    for stats in games[STATS].to_numpy().tolist():
        table.add(stats)

    np.testing.assert_allclose(table.values(), DecayedAverages.of_games(games, SCHEMA))


def mates(*players: tuple[str, float, str | None, int]) -> list[TeamMate]:
    return [TeamMate(*player) for player in players]


def test_the_scale_grows_when_a_team_mate_cannot_play() -> None:
    starters = [(str(number), 40.0, None, 0) for number in range(1, 6)]
    full = mates(("me", 40.0, None, 0), *starters)

    assert minutes_scale("me", 40.0, full) == pytest.approx(1.0)
    for status, missed in (("Out", 0), ("Doubtful", 0), (None, 2)):
        short = mates(("me", 40.0, None, 0), *starters[1:], ("1", 40.0, status, missed))
        assert minutes_scale("me", 40.0, short) == pytest.approx(240 / 200)
    # A questionable player counts as a player who can play, and so does one who missed 1 game.
    assert minutes_scale("me", 40.0, mates(*starters[1:], ("1", 40.0, "Questionable", 5))) == pytest.approx(1.0)
    assert minutes_scale("me", 40.0, mates(*starters[1:], ("1", 40.0, None, 1))) == pytest.approx(1.0)


def test_the_player_counts_once_and_few_known_players_do_not_blow_up_the_scale() -> None:
    assert minutes_scale("me", 40.0, mates(("me", 40.0, "Out", 0))) == 2.0


def test_the_team_mates_of_the_app_had_their_last_game_for_the_team() -> None:
    days = [
        pd.Timestamp.fromisoformat("2024-01-10"),
        pd.Timestamp.fromisoformat("2024-01-08"),
        pd.Timestamp.fromisoformat("2024-01-06"),
    ]

    def played(day: pd.Timestamp, team_id: str) -> pd.DataFrame:
        return games_of([10.0]).assign(game_date=day, team_id=team_id)

    games = {
        "here": played(days[0], "t"),
        "injured": played(days[2], "t"),
        "long gone": played(pd.Timestamp.fromisoformat("2023-12-01"), "t"),
        "sold": played(days[0], "other"),
        "bought": played(days[0], "other"),
    }
    averages = {player: DecayedAverages.of_games(rows, SCHEMA) for player, rows in games.items()}

    found = read_team_mates(games, averages, "t", days, {"here": "Probable"}, SCHEMA, {"bought"})

    assert [(mate.player_id, mate.status, mate.missed_games, mate.joined) for mate in found] == [
        ("here", "Probable", 0, False),
        ("injured", None, 2, False),
        ("bought", None, 0, True),
    ]
    assert {mate.usual_minutes for mate in found} == {30.0}


def season_table(reports: pd.DataFrame) -> pd.DataFrame:
    """Return the features of 6 players of 1 team who play 40 minutes in each of 7 games."""
    game_ids = [f"g{number}" for number in range(7)]
    games = pd.DataFrame(
        {
            "game_id": game_ids,
            "game_date": pd.date_range("2024-01-01", periods=7, freq="2D"),
            "season_start": 2023,
            "home_team_id": "t",
            "away_team_id": "other",
            "home_score": 110.0,
            "away_score": 100.0,
        }
    )
    numbers = dict.fromkeys({*SCHEMA.player_history, *SCHEMA.player_targets, "free_throws_attempted"}, 10.0)
    stats = {**numbers, "starting_position": "G"}
    rows = [
        {**stats, "minutes": 40.0, "game_id": game_id, "player_id": player, "team_id": "t"}
        for game_id in game_ids
        for player in "abcdef"
        # The star does not play the last game.
        if (game_id, player) != ("g6", "a")
    ]
    return build_player_features(pd.DataFrame(rows), games, reports, SCHEMA)


def test_the_table_uses_the_report_of_the_game_and_not_who_really_played() -> None:
    no_reports = pd.DataFrame(columns=list(SCHEMA.injury_reports))
    out = pd.DataFrame([{"game_id": "g6", "team_id": "t", "person_id": "a", "status": "Out"}])

    surprise = season_table(no_reports).set_index("game_id")
    known = season_table(out).set_index("game_id")

    assert surprise.loc["g6", "minutes_scale"].tolist() == pytest.approx([1.0] * 5)
    assert known.loc["g5", "minutes_scale"].tolist() == pytest.approx([1.0] * 6)
    assert known.loc["g6", "minutes_scale"].tolist() == pytest.approx([1.2] * 5)
    assert known.loc["g6", "minutes_scaled"].tolist() == pytest.approx([48.0] * 5)
    assert known.loc["g6", "last_minutes"].tolist() == [40.0] * 5


def test_the_usual_minutes_use_the_decay_of_the_config() -> None:
    games = games_of([1.0, 1.0]).assign(minutes=[10.0, 30.0])
    weight = 0.5 ** (1 / SCHEMA.player_level_decay)

    usual = usual_minutes(DecayedAverages.of_games(games, SCHEMA), SCHEMA)

    assert usual == pytest.approx((10 * weight + 30) / (1 + weight))
