"""Check timing and optimization in margin-rating experiments."""

import copy
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

from experiment_margin_ratings import fit_coordinate, margin_features
from experiment_results import predict


class MarginRatingTests(unittest.TestCase):
    def test_same_day_results_cannot_change_ratings(self):
        games = [
            {
                "id": str(i),
                "day": date(2024, 1, 1 if i < 2 else 2),
                "season": 2023,
                "home": "A",
                "away": "B",
                "margin": 10,
            }
            for i in range(3)
        ]
        changed = copy.deepcopy(games)
        changed[0]["margin"] = -100
        before, after = margin_features(games), margin_features(changed)
        self.assertEqual(before["0"], after["0"])
        self.assertEqual(before["1"], after["1"])
        self.assertNotEqual(before["2"], after["2"])

    def test_coordinate_fit_reduces_objective_and_learns_direction(self):
        rows = [
            {"x": [i], "game": {"y": int(i > 10), "day": date(2024, 1, 1)}}
            for i in range(20)
        ]
        model = fit_coordinate(rows, [0])
        self.assertLess(
            model["optimizer"]["final_objective"],
            model["optimizer"]["initial_objective"],
        )
        p = predict(model, [{"x": [0]}, {"x": [19]}])
        self.assertLess(p[0], 0.5)
        self.assertGreater(p[1], 0.5)

    def test_new_season_rating_shrinks_before_new_outcomes(self):
        games = [
            {
                "id": "1",
                "day": date(2024, 4, 1),
                "season": 2023,
                "home": "A",
                "away": "B",
                "margin": 10,
            },
            {
                "id": "2",
                "day": date(2024, 10, 1),
                "season": 2024,
                "home": "A",
                "away": "B",
                "margin": -10,
            },
        ]
        ratings = margin_features(games)
        self.assertAlmostEqual(ratings["2"][0], 2 * 0.025 * (10 - 2.5) * 0.5)


if __name__ == "__main__":
    unittest.main()
