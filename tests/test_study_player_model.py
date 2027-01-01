import importlib.util
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('study_player_model', Path(__file__).resolve().parents[1]/'scripts/study_player_model.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class StudyPlayerModelTests(unittest.TestCase):
    def test_a_season_is_scored_by_a_model_of_the_earlier_seasons(self):
        seen = []

        class Model:
            def fit(self, x, y):
                seen.append(sorted(set(x['signal'])))
                return self

            def predict(self, x):
                return np.full((len(x), 4), -1.0)

        rows = pd.DataFrame([{'season_start': season, 'signal': season, **dict.fromkeys(m.TARGETS, 1.0)} for season in range(2018, 2023)])
        predicted = m.rolling(rows, [2021, 2022], Model, ['signal'], 2019)
        self.assertEqual(seen, [[2019, 2020], [2019, 2020, 2021]])
        # A prediction is never below 0.
        self.assertEqual(predicted.tolist(), [[0.0] * 4] * 2)

    def test_the_grouped_range_is_wider_for_large_predictions(self):
        random = np.random.default_rng(1)
        predicted = random.uniform(0, 30, 20000)
        errors = random.normal(0, 1 + predicted / 4)
        low, high = m.range_rules(errors, predicted)['grouped'](np.array([12.0, 29.0]))
        self.assertGreater(high[1] - low[1], high[0] - low[0])
        low, high = m.range_rules(errors, predicted)['fixed'](np.array([12.0, 29.0]))
        self.assertAlmostEqual(high[1] - low[1], high[0] - low[0])

    def test_the_interval_holds_a_constant_gain(self):
        days = pd.Series(pd.date_range('2024-01-01', periods=20))
        self.assertEqual(m.interval(np.full(20, 0.5), days), [0.5, 0.5, 0.5])


if __name__ == '__main__':
    unittest.main()
