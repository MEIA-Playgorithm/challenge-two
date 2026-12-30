import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import study_closing as closing  # noqa: E402
import study_q_learning as study  # noqa: E402

PLAY, REST = study.PLAY, study.REST
# A game of 2 steps with 2 leads: behind (0) and ahead (1). To play always moves ahead and costs 0.1. To rest keeps the
# lead and is free. A win is worth 1.
AHEAD, SAME = np.array([[0.0, 1.0], [0.0, 1.0]]), np.eye(2)
SMALL = study.Problem([[AHEAD, SAME], [AHEAD, SAME]], [[0.1, 0.0], [0.1, 0.0]], np.array([0.0, 1.0]))
BEHIND = np.array([1.0, 0.0])


def model():
    noise = {0: 0.2, 2: 0.4, 5: 0.4}
    return {'starter_points': 0.5, 'steps': [{'lead_change': -0.02, 'strength_change': 0.0, 'usual_starters': 2.5,
                                              'noise': noise} for _ in range(study.STEPS)]}


def quarter(leads, starters, game='g', season=2020, day='2020-01-01'):
    """Return the rows of 1 last quarter. leads holds the lead at each mark, with the last one at the end."""
    return pd.DataFrame([{'game': game, 'team': 1, 'season': season, 'day': day, 'step': step, 'lead': lead,
                          'after': after, 'ours': count}
                         for step, lead, after, count in zip(closing.LAST_QUARTER, leads, leads[1:], starters)])


class ExactSolutionTest(unittest.TestCase):
    def test_solves_a_small_game_as_by_hand(self):
        q = study.solve_exact(SMALL)
        np.testing.assert_allclose(q[1], [[0.9, 0.0], [0.9, 1.0]])
        np.testing.assert_allclose(q[0], [[0.9, 0.9], [0.9, 1.0]])
        self.assertFalse(study.greedy(q)[0, 0])  # Play wins a tie.

    def test_a_discount_makes_the_late_win_smaller(self):
        q = study.solve_exact(SMALL, gamma=0.5)
        np.testing.assert_allclose(q[0], [[0.4, 0.45], [0.4, 0.5]])

    def test_gives_the_same_rule_as_the_closing_study(self):
        problem = study.closing_problem(model(), 0.0005)
        rule = closing.rest_rule(model(), closing.kernels(model()), 0.0005)
        np.testing.assert_array_equal(study.greedy(study.solve_exact(problem)), np.array(rule))

    def test_the_value_of_the_best_policy_is_the_best_q(self):
        problem = study.closing_problem(model(), 0.0005)
        q = study.solve_exact(problem)
        np.testing.assert_allclose(study.policy_values(problem, study.greedy(q)), q[0].max(axis=1))
        start = np.full(study.LEADS, 1/study.LEADS)
        score = study.against_exact(problem, study.greedy(q), start)
        self.assertAlmostEqual(score['value_gap_points'], 0.0)
        self.assertAlmostEqual(score['same_action'], 1.0)


class QLearningTest(unittest.TestCase):
    def test_the_update_uses_the_best_next_value_and_no_future_at_the_end(self):
        # No exploration: with a table of zeros, play wins each tie.
        q = study.q_learning(SMALL, BEHIND, (1, 2), 0.5, (0.0, 0.0), 0)
        # Episode 1: 0.5 * (-0.1 + 0 - 0), then at the end 0.5 * (-0.1 + 1 - 0).
        self.assertAlmostEqual(q[1][0, 0, PLAY], -0.05)
        self.assertAlmostEqual(q[1][1, 1, PLAY], 0.45)
        # Episode 2 rests first, because play is now below 0. Then it plays at the end, from behind.
        self.assertAlmostEqual(q[2][0, 0, REST], 0.0)
        self.assertAlmostEqual(q[2][1, 0, PLAY], 0.45)

    def test_learns_the_exact_values_of_a_small_game(self):
        q = study.q_learning(SMALL, np.array([0.5, 0.5]), (20_000,), 'decay', (0.5, 0.5), 1)[20_000]
        np.testing.assert_allclose(q, study.solve_exact(SMALL), atol=0.01)

    def test_the_same_seed_gives_the_same_table(self):
        first, second = (study.q_learning(SMALL, BEHIND, (50,), 0.1, (1.0, 0.05), 3)[50] for _ in range(2))
        np.testing.assert_array_equal(first, second)

    def test_a_smaller_difference_needs_more_visits(self):
        cheap, dear = (study.needed_visits(study.closing_problem(model(), price)) for price in (0.0002, 0.01))
        self.assertGreater(cheap[0, 95], dear[0, 95])


class OfflineTest(unittest.TestCase):
    def test_reads_the_real_moves(self):
        step, now, action, reward, following, last = study.logged_moves(
            quarter([20, 21, 22, 23, 24, 25, 26], [3, 0, 1, 0, 0, 0]), 0.001, 1)
        self.assertEqual(action.tolist(), [PLAY, REST, PLAY, REST, REST, REST])
        self.assertEqual((now-60).tolist(), [20, 21, 22, 23, 24, 25])
        self.assertEqual((following-60).tolist(), [21, 22, 23, 24, 25, 26])
        np.testing.assert_allclose(reward, [-0.006, 0, -0.002, 0, 0, 1])
        self.assertEqual(last.tolist(), [False]*5+[True])
        self.assertEqual(step.tolist(), list(range(6)))

    def test_a_cell_holds_the_same_leads_on_both_sides(self):
        self.assertEqual((study.cell([-3, -2, -1, 0, 1, 2, 4, 5], 3)-20).tolist(), [-1, -1, 0, 0, 0, 1, 1, 2])
        for width in study.WIDTHS:
            rows = study.cell(closing.MARGINS, width)
            self.assertEqual((rows.min(), rows.max()), (0, 2*(60//width)))

    def test_an_action_with_few_moves_does_not_count(self):
        rows = pd.concat([quarter([10]*7, [3]*6)]*5+[quarter([10]*7, [0]*6)])
        self.assertEqual(study.learn_offline(rows, 0.0002, 1, 1)[:, 70].tolist(), [True]*6)
        self.assertEqual(study.learn_offline(rows, 0.0002, 1, 3).sum(), 0)

    def test_the_replay_finds_the_means_of_the_log(self):
        # From a lead of 1, rest wins 1 of 4 games and play wins 3 of 4.
        rows = pd.concat([quarter([1]*6+[end], [count]*6) for count, ends in ((0, (2, -2, -2, -2)), (5, (2, 2, 2, -2)))
                          for end in ends])
        q, _ = study.batch_q_learning(study.logged_moves(rows, 0.0, 1), 1, 1)
        np.testing.assert_allclose(q[:, 61], [[0.75, 0.75]]*5+[[0.75, 0.25]], atol=1e-9)

    def test_a_simulated_log_starts_from_the_real_leads(self):
        rng = np.random.default_rng(0)
        real = pd.concat([quarter(rng.integers(-20, 21, 7), rng.integers(0, 6, 6), str(k)) for k in range(300)])
        log = study.simulated_log(model(), real, rng)
        first = closing.LAST_QUARTER[0]
        self.assertEqual(log.lead[log.step == first].tolist(), real.lead[real.step == first].tolist())
        self.assertEqual(log.lead[log.step == first+1].tolist(), log.after[log.step == first].tolist())

    def test_the_chance_of_rest_depends_on_the_choice_before(self):
        # Each coach keeps his first choice: 1 of 2 rests in the first step, and then always or never.
        rows = pd.concat([quarter([20]*7, [0 if k % 2 else 5]*6, str(k)) for k in range(800)])
        chances = study.rest_chances(rows)[:, :, 80]
        np.testing.assert_allclose(chances, [[0.5]+[0.0]*5, [0.5]+[1.0]*5])

    def test_a_game_counts_only_when_the_coach_followed_the_rule(self):
        rows = pd.concat([quarter([20]*7, [0 if k < 200 else 5]+[5]*5, str(k)) for k in range(800)])
        # These games rest at each step, far from the rule. They count with a weight of 1.
        rows = pd.concat([rows]+[quarter([-20]*7, [0]*6, f'other {k}') for k in range(200)])
        rest = np.zeros((study.STEPS, study.LEADS), bool)
        rest[0, closing.MARGINS >= 15] = True
        _, weights, wins, _ = study.weighted_games(rows, rows, {'rule': rest}, 0.0)
        self.assertEqual((weights['rule'] > 0).sum(), 400)
        np.testing.assert_allclose(weights['rule'].max(), 4.0)  # 1 of 4 coaches rests here.
        self.assertEqual(wins.mean(), 0.8)


if __name__ == '__main__':
    unittest.main()
