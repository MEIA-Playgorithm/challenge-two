"""Check temporal isolation and aggregation in the standalone experiment."""

import copy
import csv
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

from experiment_results import audit_saved, build_rows, fit_logistic, predict


def game(identifier, day, margin, season=2023):
    return {
        "id": identifier,
        "day": date.fromisoformat(day),
        "season": season,
        "home": "A",
        "away": "B",
        "margin": margin,
        "y": int(margin > 0),
    }


class ExperimentTests(unittest.TestCase):
    def test_same_day_and_future_results_cannot_change_features(self):
        games = [
            game("1", "2024-01-01", 10),
            game("2", "2024-01-02", -5),
            game("3", "2024-01-02", 3),
            game("4", "2024-01-03", 6),
        ]
        changed = copy.deepcopy(games)
        for g in changed[1:]:
            g["margin"], g["y"] = 100, 1
        original, modified = build_rows(games), build_rows(changed)
        self.assertEqual([r["x"] for r in original[:3]], [r["x"] for r in modified[:3]])
        self.assertNotEqual(original[3]["x"], modified[3]["x"])

    def test_forecast_does_not_depend_on_future_prefix(self):
        games = [
            game("1", "2024-01-01", 10),
            game("2", "2024-01-02", -5),
            game("3", "2024-01-03", 6),
        ]
        self.assertEqual(build_rows(games)[1]["x"], build_rows(games[:2])[1]["x"])

    def test_training_scaling_uses_only_training_rows(self):
        rows = [{"x": [0.0], "game": {"y": 0}}, {"x": [2.0], "game": {"y": 1}}]
        model = fit_logistic(rows, [0], 0.02, iterations=10)
        before = copy.deepcopy(model)
        probabilities = predict(model, [{"x": [1000.0]}, {"x": [-1000.0]}])
        self.assertEqual(model, before)
        self.assertEqual(model["centers"], [1.0])
        self.assertGreater(probabilities[0], probabilities[1])

    def test_away_probabilities_are_complements_and_total_one_win_per_game(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "predictions.csv"
            with path.open("w") as stream:
                writer = csv.writer(stream)
                writer.writerow(
                    [
                        "home_team_id",
                        "away_team_id",
                        "probability_logistic_C0.1",
                        "home_win",
                    ]
                )
                writer.writerow(["A", "B", 0.8, 1])
                writer.writerow(["B", "A", 0.3, 0])
            audit = audit_saved(path)
        self.assertAlmostEqual(audit["A"]["expected_wins"], 1.5)
        self.assertAlmostEqual(sum(r["expected_wins"] for r in audit.values()), 2.0)
        self.assertEqual(audit["A"]["actual_wins"], 2)


if __name__ == "__main__":
    unittest.main()
