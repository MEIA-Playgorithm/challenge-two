"""A player who is not on the injury report and missed the last games of the team does not play."""

from datetime import date

import pandas as pd
import pytest

from ai.decision.plan_problem import player_options
from ai.evaluation.absence_study import RuleTrial, attendance, score_rules
from ai.prediction.player_description import availability
from ai.prediction.player_reader import GameRoster, PlayerFacts
from test_plan import DECISION, MINUTES, plan_player


def roster(last_games: dict[str, str], team_days: list[str]) -> GameRoster:
    return GameRoster(
        game_id="g",
        team_id="t",
        day=pd.Timestamp.fromisoformat("2024-01-20"),
        season_start=2023,
        home=True,
        player_ids=[*last_games, "new"],
        played={
            player: pd.DataFrame({"game_date": [pd.Timestamp.fromisoformat(day)]}) for player, day in last_games.items()
        },
        injuries={},
        report_time=None,
        facts=PlayerFacts({}, {}, {}),
        team_days=[pd.Timestamp.fromisoformat(day) for day in team_days],
    )


def test_the_missed_games_are_the_team_games_after_his_last_one() -> None:
    team = roster({"a": "2024-01-18", "b": "2024-01-14"}, ["2024-01-18", "2024-01-16", "2024-01-14"])
    assert [team.missed_games(player) for player in ("a", "b", "new")] == [0, 2, 0]


def test_the_first_game_of_a_season_has_no_missed_games() -> None:
    assert roster({"a": "2023-04-01"}, []).missed_games("a") == 0


@pytest.mark.parametrize(
    ("status", "missed_games", "expected"),
    [
        (None, 0, 1.0),
        (None, 1, 1.0),
        (None, 2, 0.0),
        # The injury report wins over the missed games.
        ("Questionable", 5, 1.0),
        ("Available", 5, 1.0),
        ("Doubtful", 0, 0.0),
        ("Out", 0, 0.0),
    ],
)
def test_the_rule_reads_the_report_first(status: str | None, missed_games: int, expected: float) -> None:
    assert availability(status, missed_games, None) == expected


def test_the_coach_can_bring_a_player_back_from_the_bench_or_as_a_starter() -> None:
    free = player_options(plan_player(), None, 36, MINUTES, DECISION)
    assert player_options(plan_player(), "in", 36, MINUTES, DECISION) == free
    assert len(player_options(plan_player(), "out", 36, MINUTES, DECISION)) == 1


def test_the_attendance_counts_the_players_with_no_line_on_the_report() -> None:
    days = pd.date_range("2024-01-01", periods=12)
    games = pd.DataFrame(
        {
            "game_id": [str(i) for i in range(12)],
            "season_start": 2023,
            "game_date": days,
            "home_team_id": "h",
            "away_team_id": "w",
        }
    )
    # Player a plays every game. Player b misses the games 8, 9 and 10 and comes back in the last one.
    played = [(str(i), "a", "h", 30.0) for i in range(12)] + [
        (str(i), "b", "h", 25.0) for i in range(12) if i not in (8, 9, 10)
    ]
    box_scores = pd.DataFrame(played, columns=["game_id", "player_id", "team_id", "minutes"])
    reports = pd.DataFrame({"game_id": ["10", "11"], "team_id": "h", "person_id": "z"})

    rows = {row.missed_games: (row.players, row.played) for row in attendance(games, box_scores, reports)}
    assert rows == {0: (2, 1.0), 2: (1, 0.0), 3: (1, 1.0)}


def test_the_scores_of_the_rule_compare_with_no_rule() -> None:
    day = date(2024, 1, 1)
    trials = [[RuleTrial(day, -10.0, 0.2, 0), RuleTrial(day, -7.0, 0.1, 1)]] * 2
    none, two = score_rules(trials, (99, 2))
    assert (none.change.mean, two.change.mean, two.absent_share, two.wrongly_out) == (0.0, 3.0, 0.1, 1.0)
