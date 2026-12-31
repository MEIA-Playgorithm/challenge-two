import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import study_pairs as study  # noqa: E402
from pair_effects import GAME_SECONDS, Likelihood, design, fit  # noqa: E402
from pair_rules import apriori, chance_together, rules  # noqa: E402
from pair_stints import margins_at, quarter_lineups, shared_stints  # noqa: E402

# The 9 baskets of lecture 07, with the items A to E.
LECTURE = ['ABE', 'BD', 'BC', 'ABD', 'AC', 'BC', 'AC', 'ABCE', 'ABC']


def games(rng, pair_points, count=6000):
    """Return stints of 2 teams of 8 players. The players 0 and 1 of the home team add pair_points when they meet."""
    rows = []
    for number in range(count):
        ours = frozenset(f'h{p}' for p in rng.choice(8, 5, replace=False))
        theirs = frozenset(f'a{p}' for p in rng.choice(8, 5, replace=False))
        points = pair_points*({'h0', 'h1'} <= ours)+rng.normal(0, 5)
        rows.append((str(number), ours, theirs, 288.0, points*288/GAME_SECONDS))
    return pd.DataFrame(rows, columns=['game', 'ours', 'theirs', 'seconds', 'change'])


class StintsTest(unittest.TestCase):
    def test_a_substitute_replaces_the_player_who_goes_out(self):
        rows = [(720.0, '', p) for p in 'abcde']+[(500.0, 'out', 'a'), (500.0, 'in', 'f')]
        self.assertEqual(quarter_lineups(rows), [(720.0, frozenset('abcde')), (500.0, frozenset('bcdef'))])

    def test_a_change_before_the_quarter_leaves_1_lineup(self):
        rows = [(720.0, 'out', 'a'), (720.0, 'in', 'f')]+[(700.0, '', p) for p in 'bcde']
        self.assertEqual(quarter_lineups(rows), [(720.0, frozenset('bcdef'))])

    def test_a_quarter_without_5_known_players_does_not_count(self):
        self.assertIsNone(quarter_lineups([(720.0, '', p) for p in 'abcd']))

    def test_the_stints_change_when_1_team_changes(self):
        home = [(720.0, 'H1'), (300.0, 'H2')]
        away = [(720.0, 'A1'), (400.0, 'A2')]
        self.assertEqual(shared_stints(home, away), [(720.0, 400.0, 'H1', 'A1'), (400.0, 300.0, 'H1', 'A2'),
                                                     (300.0, 0.0, 'H2', 'A2')])

    def test_the_margin_comes_from_the_largest_total_so_far(self):
        # The event with 5 points is in the wrong place: it has a later time and an old score.
        played, total, margin = np.array([10., 20., 30.]), np.array([2., 7., 5.]), np.array([2., 3., 1.])
        np.testing.assert_array_equal(margins_at(played, total, margin, np.array([5., 10., 25., 40.])), [0, 2, 3, 3])

    def test_a_stint_counts_the_middles_of_the_minutes(self):
        self.assertEqual(study.marks(720, 0), 12)
        self.assertEqual(sum(study.marks(a, b) for a, b in ((720, 685), (685, 200), (200, 0))), 12)


class RulesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.support = apriori([[item in basket for item in 'ABCDE'] for basket in LECTURE], 2/9)

    def test_apriori_finds_the_13_sets_of_the_lecture(self):
        names = {''.join('ABCDE'[item] for item in items) for items in self.support}
        self.assertEqual(names, {'A', 'B', 'C', 'D', 'E', 'AB', 'AC', 'AE', 'BC', 'BD', 'BE', 'ABC', 'ABE'})

    def test_the_rules_have_the_numbers_of_the_lecture(self):
        found = {(rest, then): (share, sure, lift) for rest, then, share, sure, lift in rules(self.support, 0.6)}
        np.testing.assert_allclose(found[(0,), 1], (4/9, 4/6, 4/6/(7/9)))
        np.testing.assert_allclose(found[(4,), 0], (2/9, 1, 1.5))
        self.assertNotIn(((1,), 0), found)

    def test_chance_keeps_the_minutes_of_each_player(self):
        shares = [.8, .75, .7, .7, .6, .5, .45, .3, .2]
        chance = chance_together(shares)
        np.testing.assert_allclose(np.diag(chance), shares, atol=1e-3)
        # Each player on court has 4 team mates there.
        np.testing.assert_allclose(chance.sum(axis=1), 5*np.array(shares), atol=5e-3)

    def test_chance_with_equal_players_is_a_random_draw(self):
        self.assertAlmostEqual(chance_together([.5]*10)[0, 1], 5/10*4/9, places=4)

    def test_2_players_who_never_meet_are_apart(self):
        # The players a and b share 1 place, and the others share the other 4.
        rng = np.random.default_rng(1)
        lineups = [frozenset(['ab'[minute % 2], *rng.choice(list('cdefgh'), 4, replace=False)]) for minute in range(48)]
        pair = study.meetings([('1', lineups)])['a', 'b']
        self.assertEqual(pair[4], 0)
        self.assertGreater(pair[5], 5)
        self.assertEqual(study.sure(pair, False, True, 0), 1)
        self.assertLess(study.sure(pair, False, True, 1), 0.8)


class EffectsTest(unittest.TestCase):
    def test_the_fit_finds_a_hidden_pair(self):
        stints = games(np.random.default_rng(1), 10)
        single, double, target, weights, keys = design(stints)
        _, parts = fit(single, double, target, weights, 1, 1)
        place = keys[1]['h0', 'h1']
        self.assertEqual(int(np.argmax(np.abs(parts))), place)
        self.assertGreater(parts[place], 5)

    def test_the_fit_is_the_exact_ridge_solution(self):
        single, double, target, weights, _ = design(games(np.random.default_rng(2), 3, 300))
        values, parts = fit(single, double, target, weights, 2, 5)
        x = np.hstack([single.toarray(), double.toarray()])
        penalty = np.r_[1e-6, np.full(single.shape[1]-1, 2.0), np.full(double.shape[1], 5.0)]
        exact = np.linalg.solve((x.T*weights) @ x+np.diag(penalty), x.T @ (weights*target))
        np.testing.assert_allclose(np.r_[values, parts], exact, atol=1e-4)

    def test_the_likelihood_is_the_one_of_the_normal_model(self):
        single, double, target, weights, _ = design(games(np.random.default_rng(3), 3, 200))
        model = Likelihood(single, double, target, weights)
        x = np.hstack([single.toarray(), double.toarray()])

        def direct(player, pair):
            spread = np.r_[1e6, np.full(single.shape[1]-1, 1/player), np.full(double.shape[1], 1/pair)]
            cover = (x*spread) @ x.T+np.diag(1/weights)
            noise = target @ np.linalg.solve(cover, target)/len(target)
            return len(target)*np.log(noise)+np.linalg.slogdet(cover)[1]
        self.assertAlmostEqual(model.score(2, 5)[0]-model.score(9, 50)[0], direct(2, 5)-direct(9, 50), places=3)

    def test_the_spread_of_the_pairs_is_0_when_the_scores_have_none(self):
        curve = [float(5+number) for number in range(len(study.SPREAD_PENALTIES))][::-1]
        found = study.profile([curve], 20.0)
        self.assertEqual((found['best_spread'], found['lower'], found['likelihood_ratio']), (0.0, 0.0, 0.0))
        self.assertGreater(found['upper'], 0)

    def test_an_interval_holds_the_mean(self):
        rows = np.column_stack([np.arange(50.), np.ones(50)])
        mean, low, high = study.interval(rows, range(50), lambda s: s[0]/s[1])
        self.assertEqual(mean, 24.5)
        self.assertTrue(low < mean < high)


if __name__ == '__main__':
    unittest.main()
