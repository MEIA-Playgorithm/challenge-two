import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import study_closing as study  # noqa: E402

STARTER_POINTS = 0.4


def quarters(steps, games=3000):
    """Return both teams of simple games: 1 more starter than the opponent is worth STARTER_POINTS in each step."""
    rng = np.random.default_rng(3)
    rows = []
    for game in range(games):
        lead = float(rng.integers(-25, 26))
        for step in steps:
            ours, theirs = rng.integers(0, 6, 2)
            after = lead+STARTER_POINTS*(ours-theirs)+round(rng.normal(0, 3.6))
            rows += [(str(game), side, step, side*lead, side*after, a, b, 0.0)
                     for side, a, b in ((1, ours, theirs), (-1, theirs, ours))]
            lead = after
    return pd.DataFrame(rows, columns=['game', 'team', 'step', 'lead', 'after', 'ours', 'theirs', 'strength'])


class StudyClosingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = study.learn_model(quarters(study.LAST_QUARTER), STARTER_POINTS)

    def test_a_substitute_replaces_the_player_who_goes_out(self):
        rows = [(720, '', p, True) for p in 'abcde']+[(500, 'out', 'a', True), (500, 'in', 'f', False)]
        self.assertEqual(study.lineups(rows), [5, 5, 4, 4, 4, 4])

    def test_a_quarter_without_5_known_players_does_not_count(self):
        self.assertIsNone(study.lineups([(720, '', p, True) for p in 'abcd']))

    def test_finds_the_points_of_a_starter(self):
        found = study.starter_effect(quarters(study.FIRST_QUARTER), np.random.default_rng(0))
        self.assertAlmostEqual(found['points'], STARTER_POINTS, delta=0.03)
        self.assertTrue(found['low'] < STARTER_POINTS < found['high'])

    def test_the_rule_rests_sooner_when_the_price_is_higher(self):
        matrices = study.kernels(self.model)
        cheap, dear = (study.limits(study.rest_rule(self.model, matrices, price)) for price in (0.0002, 0.002))
        self.assertTrue(all(d['ahead'] < c['ahead'] for c, d in zip(cheap, dear)))

    def test_no_price_means_no_rest_in_an_open_game(self):
        rule = study.rest_rule(self.model, study.kernels(self.model), 0.0)
        self.assertFalse(any(rest[np.abs(study.MARGINS) <= 10].any() for rest in rule))

    def test_2_equal_teams_that_play_the_same_win_half_of_the_games(self):
        mix = [np.tile(study.usual_mix(self.model, i), (len(study.MARGINS), 1)) for i in range(study.QUARTER_STEPS)]
        wins, _ = study.score_mix(study.kernels(self.model), mix)
        self.assertAlmostEqual(wins[len(study.MARGINS)//2], 0.5, places=3)


if __name__ == '__main__':
    unittest.main()
