from datetime import date, timedelta

import numpy as np
import pandas as pd

from ai.evaluation.season_study import early_errors, line_rule, phase_of, score_margins, shifted_rule

DAY = date(2024, 10, 22)
TEAMS = 8


def test_the_phase_comes_from_the_games_already_played() -> None:
    phases = phase_of(pd.Series([0, 4, 5, 10, 20, 40, 81]))

    assert list(phases) == [
        "games 1 to 5",
        "games 1 to 5",
        "games 6 to 10",
        "games 11 to 20",
        "games 21 to 40",
        "games 41 to 82",
        "games 41 to 82",
    ]


def test_the_shifted_rule_learns_its_shift_from_the_train_rows_only() -> None:
    train = pd.DataFrame({"rule": [1.0, 3.0], "target": [3.0, 5.0]})
    scored = pd.DataFrame({"rule": [10.0, np.nan], "target": [0.0, 0.0]})

    # The shift is 2, and a missing value becomes the train mean.
    assert shifted_rule(train, scored, "rule", "target").tolist() == [12.0, 4.0]


def test_the_line_rule_finds_the_line_of_the_train_rows() -> None:
    train = pd.DataFrame({"rule": [0.0, 1.0, 2.0], "target": [1.0, 3.0, 5.0]})
    scored = pd.DataFrame({"rule": [4.0, np.nan]})

    np.testing.assert_allclose(line_rule(train, scored, "rule", "target"), [9.0, 3.0])


def test_the_margin_score_compares_the_model_with_the_rules() -> None:
    rows = pd.DataFrame(
        {
            "game_date": [DAY + timedelta(days=day) for day in range(4)],
            "actual": [10.0, -10.0, 10.0, -10.0],
            "predicted": [8.0, -8.0, 8.0, 8.0],
            "season_margin": [0.0] * 4,
            "team_rating": [10.0, -10.0, 10.0, -10.0],
            "sigma": [10.0] * 4,
        }
    )

    score = score_margins(rows)

    assert score.error == 6.0
    assert score.season_margin_gain.mean == 4.0
    assert score.team_rating_gain.mean == -6.0
    assert score.right == 0.75
    assert score.home_won == 0.5
    assert 0.78 < score.said < 0.79


def season(carried: float) -> pd.DataFrame:
    """Return 60 rounds of games. Each team adds its own error to the first rounds, and a part of it to the others."""
    random = np.random.default_rng(1)
    rows = []
    for year in range(6):
        strength = random.normal(0, 10, TEAMS)
        for round_number in range(60):
            order = random.permutation(TEAMS)
            for home, away in zip(order[::2], order[1::2], strict=True):
                gap = strength[home] - strength[away]
                rows.append(
                    {
                        "season": year,
                        "home_team_id": str(home),
                        "away_team_id": str(away),
                        "predicted": 0.0,
                        "actual": gap * (1 if round_number < 20 else carried),
                    }
                )
    return pd.DataFrame(rows)


def test_an_error_that_stays_is_carried_and_one_that_ends_is_not() -> None:
    stays = early_errors(season(1.0), 20, 20)
    ends = early_errors(season(0.0), 20, 20)

    assert stays.teams == 6 * TEAMS
    assert stays.carried.low > 0.7
    assert ends.carried.mean == 0
