import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, Ridge

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import study_game_models as study  # noqa: E402


def table():
    """Return 60 games in each season from 2019 to 2022. The margin is 2 times the input, plus noise."""
    random = np.random.default_rng(1)
    rows = pd.DataFrame({'season_start': np.repeat(range(2019, 2023), 60), 'x': random.normal(size=240)})
    return rows.assign(home_margin=2*rows.x+random.normal(scale=.1, size=240))


class Recorder(LinearRegression):
    """Remember the number of train rows of each fit."""

    sizes = []

    def fit(self, x, y):
        Recorder.sizes.append(len(x))
        return super().fit(x, y)


class StudyGameModelsTest(unittest.TestCase):
    def test_each_season_uses_only_earlier_seasons(self):
        Recorder.sizes = []
        study.rolling(table(), ['x'], Recorder, range(2020, 2023))
        self.assertEqual(Recorder.sizes, [60, 120, 180])

    def test_the_scored_season_does_not_help_to_choose_the_setting(self):
        rows = table()
        settings = [lambda: Ridge(1e6), LinearRegression]
        best, _, trial = study.nested(rows, ['x'], settings, 2022)
        self.assertEqual(best, 1)
        # Other results in the scored season change nothing.
        changed = rows.assign(home_margin=rows.home_margin.where(rows.season_start < 2022, 0))
        other, _, same = study.nested(changed, ['x'], settings, 2022)
        self.assertEqual(other, 1)
        np.testing.assert_allclose(trial, same)
        self.assertLess(rows.season_start.loc[trial.index].max(), 2022)

    def test_the_interval_of_a_fixed_gain_is_the_gain(self):
        draws = study.day_draws(np.repeat(np.arange(20), 5))
        self.assertEqual(study.interval(np.full(100, .5), draws), [.5, .5])
        self.assertTrue((draws[:, 0] == draws[:, 4]).all())

    def test_chance_scores_follow_the_confusion(self):
        won = np.array([True, True, True, True, False, False])
        scores = study.chance_scores(won, np.array([.9, .8, .2, .3, .7, .1]))
        self.assertAlmostEqual(scores['precision'], 2/3)
        self.assertAlmostEqual(scores['recall'], .5)
        self.assertAlmostEqual(scores['f1'], 4/7)
        self.assertAlmostEqual(scores['recall_away_wins'], .5)

    def test_a_copy_of_an_input_has_a_high_inflation(self):
        random = np.random.default_rng(3)
        rows = pd.DataFrame({'a': random.normal(size=500), 'c': random.normal(size=500)})
        rows['b'] = rows.a+random.normal(scale=.1, size=500)
        factors = study.collinearity(rows, ['a', 'b', 'c'])['variance_inflation']
        self.assertGreater(factors['a'], 50)
        self.assertLess(factors['c'], 1.1)


if __name__ == '__main__':
    unittest.main()
