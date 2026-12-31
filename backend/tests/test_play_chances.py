import numpy as np
import pandas as pd
import pytest

from ai.ml_client import MlClient
from ai.training import play_classifier
from ai.training.play_classifier import PLAY_CANDIDATES, PLAY_PARAMETERS, play_rule_metrics, season_chances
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


def rows_of(games: pd.DataFrame, box: pd.DataFrame, reports: pd.DataFrame) -> pd.DataFrame:
    """The rows when no report changes on the day of the game."""
    return availability_rows(games, box, reports, reports, int(games["season_start"].min()))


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
                    "home_score": 100 + number,
                    "away_score": 101,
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
    rows = rows_of(games, box, reports)
    last = rows[(rows["game_id"] == "2023-3") & (rows["player_id"] == "H1")].iloc[0]
    assert (last["status_level"], last["played"]) == (0.0, 0.0)

    # Other minutes in the last game change its answer and none of its inputs.
    changed = box.assign(minutes=np.where(box["game_id"] == "2023-3", 40.0, box["minutes"]))
    again = rows_of(games, changed, reports)
    pd.testing.assert_frame_equal(rows[AVAILABILITY_FEATURES], again[AVAILABILITY_FEATURES])


def test_tonight_gives_the_same_row_with_and_without_the_future() -> None:
    """The table holds rows built with every game. Tonight, the results of the day and later do not exist."""
    games, box, reports = league(range(2022, 2024))
    final = reports.assign(status="Questionable")
    full = availability_rows(games, box, reports, final, 2022)
    compared = 0
    for day in games["game_date"]:
        known = games[games["game_date"] <= day].copy()
        known.loc[known["game_date"] == day, ["home_score", "away_score"]] = np.nan
        past = games.loc[games["game_date"] < day, "game_id"]
        opener = day == games.loc[games["season_start"] == day.year, "game_date"].min()
        # The names of the first game of a season are known before it (features/opening_squads.py).
        names = box[box["game_id"].isin(games.loc[games["game_date"] == day, "game_id"])].assign(minutes=0.0)
        boxes = pd.concat([box[box["game_id"].isin(past)], names if opener else names.iloc[:0]])
        tonight = availability_rows(known, boxes, reports, final[final["game_id"].isin(past)], 2022)
        if tonight.empty:
            continue
        of_day = [
            rows[rows["game_date"] == day].fillna({"status": "no status"}).reset_index(drop=True)
            for rows in (full, tonight)
        ]
        pd.testing.assert_frame_equal(
            of_day[0].drop(columns="played"), of_day[1].drop(columns="played"), check_dtype=False
        )
        compared += len(tonight[tonight["game_date"] == day])
    # 7 of the 8 days, with 6 players: on the first day nobody has an earlier game.
    assert compared == 42


def test_the_last_report_of_a_game_counts_only_from_the_next_game() -> None:
    games, box, reports = league(range(2023, 2024))
    # The report of the day before the third game says Questionable. On the day of the game it changes to Out.
    line = {"game_id": "2023-2", "team_id": "H", "person_id": "H1", "reason": "Knee"}
    before = pd.concat([reports, pd.DataFrame([{**line, "status": "Questionable"}])])
    final = pd.concat([reports, pd.DataFrame([{**line, "status": "Out"}])])
    rows = availability_rows(games, box, before, final, 2023)
    of_player = rows[rows["player_id"] == "H1"].set_index("game_id")
    assert of_player.loc["2023-2", "status_level"] == 2.0
    assert np.isnan(of_player.loc["2023-2", "last_level"])
    assert of_player.loc["2023-3", "last_level"] == 0.0
    assert of_player.loc["2023-3", "same_reason"] == 1.0


def test_the_seasons_before_the_first_one_only_give_the_past() -> None:
    games, box, reports = league(range(2022, 2024))
    rows = availability_rows(games, box, reports, reports, 2023)
    assert set(rows["season_start"]) == {2023}
    opener = rows[(rows["game_id"] == "2023-0") & (rows["player_id"] == "H0")].iloc[0]
    assert (opener["career_games"], opener["games_in_a_row"], opener["team_games"]) == (4.0, 4.0, 0.0)


def test_a_player_who_missed_the_last_game_is_away_and_one_with_no_minutes_is_on_the_bench() -> None:
    games, box, reports = league(range(2023, 2024))
    box = box[~((box["game_id"] == "2023-1") & (box["player_id"] == "H0"))]
    box["minutes"] = box["minutes"].mask((box["game_id"] == "2023-1") & (box["player_id"] == "H2"), 0.0)
    rows = rows_of(games, box, reports)
    third = rows[rows["game_id"] == "2023-2"].set_index("player_id")
    assert third.loc["H0", ["absent_last", "bench_last", "missed_games"]].tolist() == [1.0, 0.0, 1.0]
    assert third.loc["H2", ["absent_last", "bench_last", "missed_games"]].tolist() == [0.0, 1.0, 1.0]
    # A player with 1 missed game still counts for the others: H1 sees 2 teammates with 20 minutes.
    assert third.loc["H1", "others_minutes"] == 40.0


def test_a_season_after_one_with_no_reports_gets_no_chances(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(play_classifier, "MIN_ROWS", 10)
    rows = rows_of(*league(range(2021, 2024)))
    rows.loc[rows["season_start"] == 2021, "status"] = None
    assert set(season_chances(CountingMl(), rows)["game_id"].str[:4]) == {"2023"}


def test_the_saved_method_is_one_of_the_candidates() -> None:
    assert (play_classifier.PLAY_ALGORITHM, PLAY_PARAMETERS) in [candidate[1:] for candidate in PLAY_CANDIDATES]


def test_before_the_first_game_the_listed_players_are_the_ones_of_its_list() -> None:
    games, box, reports = league(range(2022, 2024))
    # A2 moves to H in the summer.
    moved = (box["player_id"] == "A2") & box["game_id"].str.startswith("2023")
    rows = rows_of(games, box.assign(team_id=box["team_id"].mask(moved, "H")), reports)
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
        assert (algorithm, parameters, task) == ("gradient_boosting", PLAY_PARAMETERS, "classification")
        self.sizes.append(len(inputs))
        return {"features": features, "share": float(np.mean(outputs))}

    def predict(self, model: dict, inputs: list[list[float]]) -> list[list[float]]:
        return [[model["share"]] for _ in inputs]


def test_each_season_learns_only_from_the_seasons_before_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(play_classifier, "MIN_ROWS", 10)
    rows = rows_of(*league(range(2021, 2024)))
    ml = CountingMl()
    chances = season_chances(ml, rows)
    by_season = rows.groupby("season_start").size()
    # The first season has no earlier one, so it has no chances.
    assert ml.sizes == [by_season[2021], by_season[2021] + by_season[2022]]
    assert set(chances["game_id"].str[:4]) == {"2022", "2023"}


def test_too_few_earlier_rows_give_no_chances() -> None:
    chances = season_chances(CountingMl(), rows_of(*league(range(2022, 2024))))
    assert chances.empty
    assert list(chances.columns) == list(play_classifier.CHANCE_TYPES)


def test_the_simple_rule_is_the_share_of_each_status() -> None:
    history = pd.DataFrame({"played": [1.0, 0.0, 1.0, 1.0], "missed_games": [0, 0, 0, 0]})
    # 2 Questionable players, 1 who is not on the report and 1 whose team has no report.
    history["status_level"] = [2.0, 2.0, 5.0, np.nan]
    scores = play_rule_metrics(history, history)
    # Half of the Questionable players play, and everybody else plays.
    assert scores["status_table"]["log_loss"] == pytest.approx(np.log(2) / 2)
    assert scores["played_share"]["log_loss"] > scores["status_table"]["log_loss"]
