"""Check injury deltas and query-time training and outcome boundaries."""

import copy
import sys
import unittest
from datetime import date
from pathlib import Path

import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

from finetune_availability_deltas import build_deltas
from finetune_player_impact import build_impacts
from finetune_travel import LOCATIONS, distance, travel_features
from predict_finetuned import prediction


def burden(points):
    values = [0.0] * 19
    values[1], values[16] = points, 1
    return values


class FineTuneTests(unittest.TestCase):
    def test_distance_is_symmetric_and_zero_at_same_venue(self):
        a, b = LOCATIONS["1610612738"], LOCATIONS["1610612747"]
        self.assertAlmostEqual(distance(a, a), 0)
        self.assertAlmostEqual(distance(a, b), distance(b, a))
        self.assertGreater(distance(a, b), 3000)

    def test_travel_uses_only_previous_game_venues(self):
        games = [
            {
                "id": "1",
                "day": date(2024, 1, 1),
                "season": 2023,
                "home": "1610612738",
                "away": "1610612747",
            },
            {
                "id": "2",
                "day": date(2024, 1, 2),
                "season": 2023,
                "home": "1610612747",
                "away": "1610612738",
            },
        ]
        features = travel_features(games, {})
        self.assertEqual(features["1"][0], 0)
        self.assertGreater(features["2"][0], 3000)

    def test_player_impact_cannot_use_current_game_production(self):
        games = [
            {
                "id": str(i),
                "day": date(2024, 1, i),
                "season": 2023,
                "home": "A",
                "away": "B",
            }
            for i in [1, 2, 3]
        ]
        snapshot = {
            "timestamp": "2024-01-01T18:00:00",
            "not_submitted": False,
            "players": [{"id": "p", "status": "Out"}],
        }
        snapshots = {("2", "A"): snapshot, ("3", "A"): snapshot}
        players = {
            "1": [{"id": "p", "values": [10, 2, 20, 1]}],
            "2": [{"id": "p", "values": [5, 1, 15, 0]}],
        }
        changed = copy.deepcopy(players)
        changed["2"][0]["values"] = [1000, 1000, 1000, 1000]
        before, after = (
            build_impacts(games, snapshots, players),
            build_impacts(games, snapshots, changed),
        )
        self.assertEqual(before["2"], after["2"])
        self.assertNotEqual(before["3"], after["3"])

    def test_existing_absence_has_no_new_burden_and_return_is_negative(self):
        games = [
            {
                "id": str(i),
                "day": date(2024, 1, i),
                "season": 2023,
                "home": "A",
                "away": "B",
            }
            for i in [1, 2, 3]
        ]
        teams = {
            str(i): {"home": burden(20 if i < 3 else 0), "away": burden(0)}
            for i in [1, 2, 3]
        }
        values = build_deltas(games, teams)
        self.assertEqual(values["2"][0], 0)
        self.assertEqual(values["3"][0], -20)

    def test_current_day_burden_does_not_change_other_same_day_features(self):
        games = [
            {
                "id": str(i),
                "day": date(2024, 1, 1 if i == 1 else 2),
                "season": 2023,
                "home": "A",
                "away": "B",
            }
            for i in [1, 2, 3]
        ]
        teams = {str(i): {"home": burden(i), "away": burden(0)} for i in [1, 2, 3]}
        changed = copy.deepcopy(teams)
        changed["2"]["home"][1] = 1000
        self.assertEqual(
            build_deltas(games, teams)["3"], build_deltas(games, changed)["3"]
        )

    def fixture(self):
        model = LogisticRegression().fit(
            pd.DataFrame({"feature": [-2, -1, 1, 2]}), [0, 0, 1, 1]
        )
        bundle = {
            "model": model,
            "features": ["feature"],
            "trained_through": "2025-04-01",
            "threshold": 0.47,
        }
        frame = pd.DataFrame(
            [
                {
                    "game_id": "g",
                    "game_date": "2026-01-01",
                    "home_team_id": "A",
                    "away_team_id": "B",
                    "feature": 1,
                    "home_win": 0,
                }
            ]
        )
        return bundle, frame

    def test_query_ignores_outcome_and_preserves_probability_complement(self):
        bundle, frame = self.fixture()
        a = prediction(bundle, frame, "g")
        frame.loc[0, "home_win"] = 1
        b = prediction(bundle, frame, "g")
        self.assertEqual(a, b)
        self.assertAlmostEqual(a["home_win_probability"] + a["away_win_probability"], 1)

    def test_query_rejects_training_period_and_duplicate_games(self):
        bundle, frame = self.fixture()
        bundle["trained_through"] = "2026-01-01"
        with self.assertRaises(ValueError):
            prediction(bundle, frame, "g")
        bundle["trained_through"] = "2025-01-01"
        with self.assertRaises(ValueError):
            prediction(bundle, pd.concat([frame, frame]), "g")


if __name__ == "__main__":
    unittest.main()
