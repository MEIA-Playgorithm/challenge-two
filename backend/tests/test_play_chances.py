import numpy as np
import pandas as pd
import pytest

from ai.ml_client import MlClient
from ai.training import play_classifier
from ai.training.play_classifier import play_rule_metrics, season_chances
from features.availability_features import AVAILABILITY_FEATURES, availability_rows
from features.usual_rotation import PLAY_CHANCE, absent_players, is_absent


@pytest.mark.parametrize(
    ("status", "missed_games", "chance", "expected"),
    [
        ("Out", 0, 0.99, True),  # the report wins
        ("Doubtful", 0, 0.7, False),
        ("Questionable", 0, 0.5, True),
        (None, 5, 0.8, False),  # he missed games, but the model expects him
        (None, 0, PLAY_CHANCE, False),
        (None, 0, None, False),  # no chance: the older rules
        (None, 2, None, True),
        ("Doubtful", 0, None, True),
    ],
)
def test_the_chance_decides_and_out_is_out(
    status: str | None, missed_games: int, chance: float | None, expected: bool
) -> None:
    assert is_absent(status, missed_games, chance) == expected


def test_absent_players_joins_the_report_and_the_chances() -> None:
    reports = pd.DataFrame(
        {
            "game_id": ["g"] * 3,
            "team_id": ["H"] * 3,
            "person_id": ["out", "doubtful", "unknown"],
            "status": ["Out", "Doubtful", "Doubtful"],
        }
    )
    chances = pd.DataFrame(
        {
            "game_id": ["g"] * 4,
            "team_id": ["H"] * 4,
            "player_id": ["out", "doubtful", "gone", "fine"],
            "chance": [0.9, 0.7, 0.1, 0.95],
        }
    )
    absent = absent_players(reports, chances)
    assert sorted(absent["person_id"]) == ["gone", "out", "unknown"]


def league(seasons: range) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """2 teams that meet 4 times each season. Player H1 is reported and misses the last game."""
    games, box, reports = [], [], []
    for season in seasons:
        for number in range(4):
            game = f"{season}-{number}"
            games.append(
                {
                    "game_id": game,
                    "game_date": pd.Timestamp(f"{season}-11-0{number + 1}"),
                    "season_start": season,
                    "home_team_id": "H",
                    "away_team_id": "A",
                }
            )
            for team in ("H", "A"):
                for player in range(3):
                    if (team, player, number) == ("H", 1, 3):
                        reports.append(
                            {"game_id": game, "team_id": "H", "person_id": "H1", "status": "Out", "reason": "Knee"}
                        )
                        continue
                    box.append({"game_id": game, "team_id": team, "player_id": f"{team}{player}", "minutes": 20.0})
    return pd.DataFrame(games), pd.DataFrame(box), pd.DataFrame(reports)


def test_the_rows_use_only_earlier_days() -> None:
    games, box, reports = league(range(2023, 2024))
    rows = availability_rows(games, box, reports)
    last = rows[(rows["game_id"] == "2023-3") & (rows["player_id"] == "H1")].iloc[0]
    assert (last["status_out"], last["played"]) == (1.0, 0.0)

    # Other minutes in the last game change its answer and none of its inputs.
    changed = box.assign(minutes=np.where(box["game_id"] == "2023-3", 40.0, box["minutes"]))
    again = availability_rows(games, changed, reports)
    pd.testing.assert_frame_equal(rows[AVAILABILITY_FEATURES], again[AVAILABILITY_FEATURES])


def test_before_the_first_game_the_listed_players_are_the_ones_of_its_list() -> None:
    games, box, reports = league(range(2022, 2024))
    # A2 moves to H in the summer.
    moved = (box["player_id"] == "A2") & box["game_id"].str.startswith("2023")
    rows = availability_rows(games, box.assign(team_id=box["team_id"].mask(moved, "H")), reports)
    opener = rows[rows["game_id"] == "2023-0"]
    assert sorted(opener.loc[opener["team_id"] == "H", "player_id"]) == ["A2", "H0", "H1", "H2"]
    assert sorted(opener.loc[opener["team_id"] == "A", "player_id"]) == ["A0", "A1"]


class CountingMl(MlClient):
    """It answers the share of the players who played in the rows that it learned from."""

    def __init__(self) -> None:
        self.sizes: list[int] = []

    def train(
        self,
        algorithm: str,
        features: list[str],
        targets: list[str],
        inputs: list[list[float]],
        outputs: list[list[float]],
        parameters: dict[str, float] | None = None,
        task: str | None = None,
    ) -> dict:
        assert (algorithm, parameters, task) == ("gradient_boosting", {"l2_regularization": 1.0}, "classification")
        self.sizes.append(len(inputs))
        return {"features": features, "share": float(np.mean(outputs))}

    def predict(self, model: dict, inputs: list[list[float]]) -> list[list[float]]:
        return [[model["share"]] for _ in inputs]


def test_each_season_learns_only_from_the_seasons_before_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(play_classifier, "MIN_ROWS", 10)
    rows = availability_rows(*league(range(2021, 2024)))
    ml = CountingMl()
    chances = season_chances(ml, rows)
    by_season = rows.groupby("season_start").size()
    # The first season has no earlier one, so it has no chances.
    assert ml.sizes == [by_season[2021], by_season[2021] + by_season[2022]]
    assert set(chances["game_id"].str[:4]) == {"2022", "2023"}


def test_too_few_earlier_rows_give_no_chances() -> None:
    chances = season_chances(CountingMl(), availability_rows(*league(range(2022, 2024))))
    assert chances.empty
    assert list(chances.columns) == list(play_classifier.CHANCE_TYPES)


def test_the_simple_rule_is_the_share_of_each_status() -> None:
    history = pd.DataFrame({"played": [1.0, 0.0, 1.0, 1.0], "missed_games": [0, 0, 0, 0]})
    for status in ("out", "doubtful", "questionable", "probable", "available"):
        history[f"status_{status}"] = 0.0
    history.loc[[0, 1], "status_questionable"] = 1.0
    scores = play_rule_metrics(history, history)
    # Half of the Questionable players play, and everybody else plays.
    assert scores["status_table"]["log_loss"] == pytest.approx(np.log(2) / 2)
    assert scores["played_share"]["log_loss"] > scores["status_table"]["log_loss"]
