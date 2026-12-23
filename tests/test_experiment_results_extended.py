"""Validate rich-feature timing, source conflicts and nonlinear predictions."""

import copy
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

from experiment_results import build_rows
from experiment_results_extended import (
    EXTRA_NAMES,
    FEATURE_NAMES,
    add_features,
    fit_boosted,
    fit_weighted,
    predict,
    predict_boosted,
)


def game(identifier, day, home_score=110, away_score=100):
    return {
        "id": identifier,
        "day": date.fromisoformat(day),
        "season": 2023,
        "home": "1610612738",
        "away": "1610612747",
        "home_score": home_score,
        "away_score": away_score,
        "margin": home_score - away_score,
        "y": int(home_score > away_score),
    }


def box(points, against, home):
    return {
        k: str(v)
        for k, v in {
            "points": points,
            "opponent_points": against,
            "home": home,
            "effective_fg_pct": 0.5,
            "off_rating_est": 110,
            "def_rating_est": 100,
            "field_goal_attempts": 85,
            "free_throw_attempts": 20,
            "turnovers": 12,
            "offensive_rebounds": 10,
            "defensive_rebounds": 30,
            "three_point_attempts": 35,
        }.items()
    }


class ExtendedExperimentTests(unittest.TestCase):
    def test_box_scores_enter_only_after_the_day_finishes(self):
        games = [
            game("1", "2024-01-01"),
            game("2", "2024-01-02"),
            game("3", "2024-01-02"),
            game("4", "2024-01-03"),
        ]
        boxes = {
            ("2024-01-02", "BOS", "LAL"): box(110, 100, True),
            ("2024-01-02", "LAL", "BOS"): box(100, 110, False),
        }
        changed = copy.deepcopy(boxes)
        changed["2024-01-02", "BOS", "LAL"]["effective_fg_pct"] = ".9"
        a, b = build_rows(games), build_rows(games)
        add_features(games, a, boxes)
        add_features(games, b, changed)
        self.assertEqual([r["x"] for r in a[:3]], [r["x"] for r in b[:3]])
        self.assertNotEqual(a[3]["x"], b[3]["x"])
        self.assertEqual(len(a[0]["x"]), len(FEATURE_NAMES) + len(EXTRA_NAMES))

    def test_conflicting_score_is_excluded_and_reported(self):
        games = [game("1", "2024-01-01"), game("2", "2024-01-02")]
        boxes = {("2024-01-01", "BOS", "LAL"): box(999, 100, True)}
        rows = build_rows(games)
        matched, issues = add_features(games, rows, boxes)
        self.assertEqual(matched, 0)
        self.assertEqual(issues[0]["issue"], "score_mismatch_box_excluded")
        self.assertEqual(rows[1]["x"][-2], 0)

    def test_venue_disagreement_does_not_replace_primary_venue(self):
        games = [game("1", "2024-01-01")]
        rows = build_rows(games)
        matched, issues = add_features(
            games, rows, {("2024-01-01", "BOS", "LAL"): box(110, 100, False)}
        )
        self.assertEqual(matched, 1)
        self.assertEqual(issues[0]["issue"], "venue_label_disagreement")

    def test_boosted_tree_learns_nonlinear_interval(self):
        rows = [{"x": [i], "game": {"y": int(25 <= i < 75)}} for i in range(100)]
        model = fit_boosted(rows, [0], depth=2, rounds=30, min_leaf=8, l2=1)
        p = predict_boosted(model, [{"x": [5]}, {"x": [50]}, {"x": [95]}])
        self.assertLess(p[0], 0.5)
        self.assertGreater(p[1], 0.5)
        self.assertLess(p[2], 0.5)

    def test_recency_weights_can_change_preference_without_future_data(self):
        rows = [
            {"x": [i % 2], "game": {"y": i % 2, "day": date(2020, 1, 1)}}
            for i in range(20)
        ]
        rows += [
            {"x": [i % 2], "game": {"y": 1 - i % 2, "day": date(2024, 1, 1)}}
            for i in range(4)
        ]
        older = fit_weighted(rows, [0], 0.001, None, iterations=80)
        recent = fit_weighted(rows, [0], 0.001, 365, iterations=80)
        self.assertGreater(predict(older, [{"x": [1]}])[0], 0.5)
        self.assertLess(predict(recent, [{"x": [1]}])[0], 0.5)

    def test_residual_model_preserves_base_without_trees(self):
        rows = [
            {"x": [i], "game": {"y": int(i >= 10), "day": date(2024, 1, 1)}}
            for i in range(20)
        ]
        base = fit_weighted(rows, [0], 0.02, None, iterations=30)
        residual = fit_boosted(rows, [0], depth=1, rounds=0, base_model=base)
        for expected, actual in zip(
            predict(base, rows), predict_boosted(residual, rows)
        ):
            self.assertAlmostEqual(expected, actual)


if __name__ == "__main__":
    unittest.main()
