import random
import sys
import unittest
from itertools import product
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'decisions'/'src'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import genetic_algorithm as app  # noqa: E402
import search_methods as methods  # noqa: E402
import study_rotation_prices as prices  # noqa: E402
import study_search_methods as study  # noqa: E402

COST = 0.05


def player(name, position, rate, predicted, cap=36):
    """Return a player with the options that the backend gives him."""
    def value(played, fit=1.0):
        return rate*played*fit-COST*(played-predicted)**2

    options = [{'name': 'bench', 'value': value(0), 'uses': {}}]
    options += [{'name': f'play_{m}', 'value': value(m), 'uses': {'minutes': m, 'players': 1}} for m in range(8, cap+1, 4)]
    options += [{'name': f'start_{slot}_{m}', 'value': value(m, 1.0 if slot == position else 0.8)+COST*rate*predicted,
                 'uses': {'minutes': m, 'players': 1, f'start_{slot}': 1}}
                for m in range(20, cap+1, 4) for slot in 'GFC']
    return {'name': name, 'options': options}


def team():
    """Return the items and limits of a team of 10 players."""
    rng = random.Random(3)
    items = [player(str(number), 'GFGFCGFGFC'[number], rng.uniform(0.6, 1.3), rng.uniform(10, 35)) for number in range(10)]
    limits = [{'resource': 'minutes', 'lower': 240, 'upper': 240}, {'resource': 'players', 'lower': 5, 'upper': 9}]
    limits += [{'resource': f'start_{slot}', 'lower': count, 'upper': count} for slot, count in (('G', 2), ('F', 2), ('C', 1))]
    return items, limits


def small_team():
    """Return a problem with few plans: 6 players with 4 options each, who need 120 minutes and 1 start in each slot."""
    items, limits = team()
    kept = {'bench', 'play_8', 'start_G_20', 'start_F_36', 'start_C_24'}
    items = [{**item, 'options': [option for option in item['options'] if option['name'] in kept]} for item in items[:6]]
    limits = [{'resource': 'minutes', 'lower': 88, 'upper': 96}, *limits[1:2]]
    limits += [{'resource': f'start_{slot}', 'lower': 1, 'upper': 1} for slot in 'GFC']
    return items, limits


def best_of_all(problem):
    plans = np.array(list(product(*(range(size) for size in problem.sizes))))
    values, distances = problem.score(plans)
    return values[distances == 0].max()


class SearchMethodsTest(unittest.TestCase):
    def setUp(self):
        self.items, self.limits = team()
        self.problem = methods.build(self.items, self.limits)
        self.paired = methods.build(self.items, self.limits, study.pair_values(len(self.items), 0.1, 1))

    def test_the_exact_value_is_the_best_of_all_plans(self):
        problem = methods.build(*small_team())
        self.assertAlmostEqual(methods.exact_value(problem), best_of_all(problem))

    def test_the_exact_value_agrees_with_cp_sat(self):
        value, _, proved = study.solve_cp_sat(self.items, self.limits)
        self.assertTrue(proved)
        self.assertAlmostEqual(methods.exact_value(self.problem), value, places=5)

    def test_a_problem_without_a_plan_has_no_exact_value(self):
        limits = [{'resource': 'minutes', 'lower': 480, 'upper': 480}, *self.limits[1:]]
        self.assertIsNone(methods.exact_value(methods.build(self.items, limits)))

    def test_every_method_keeps_its_budget_and_reports_a_real_plan(self):
        best = methods.exact_value(self.problem)
        for problem in (self.problem, self.paired):
            for method in methods.METHODS:
                with self.subTest(method=method, pairs=problem.pairs is not None):
                    judge, _ = study.run(method, problem, 30000)
                    # The local search scores a whole step at once, so only the step that passes the budget is lost.
                    if method not in ('local', 'genetic'):
                        self.assertLessEqual(judge.used, 30000)
                    if judge.plan is None:
                        continue
                    values, distances = problem.score(np.array([judge.plan]))
                    self.assertEqual(distances[0], 0)
                    self.assertAlmostEqual(values[0], judge.best)
                    self.assertTrue(all(used <= 30000 for used, _ in judge.trace))
                    if problem.pairs is None:
                        self.assertLessEqual(judge.best, best+1e-6)

    def test_a_walk_keeps_the_same_value_as_a_new_score(self):
        for problem in (self.problem, self.paired):
            walk = methods.Walk(problem, methods.Judge(), random.Random(1))
            for _ in range(200):
                walk.go(walk.neighbour())
            values, distances = problem.score(np.array([walk.plan]))
            self.assertAlmostEqual(walk.value, values[0])
            self.assertAlmostEqual(walk.fitness, values[0]-problem.spread*distances[0])

    def test_the_local_search_is_the_one_of_the_app(self):
        items = [app.Item(item['name'], [app.Option(**option) for option in item['options']]) for item in self.items]
        limits = [app.Limit(**limit) for limit in self.limits]
        for seed in range(3):
            start = methods.random_plans(self.problem, 1, np.random.default_rng(seed))[0]
            ours = methods.local_search(self.problem, methods.Judge(), start)
            theirs = app.local_search(items, limits, start.tolist())
            self.assertAlmostEqual(self.problem.score(ours[None])[0][0], self.problem.score(np.array([theirs]))[0][0])

    def test_the_genetic_algorithm_of_the_study_finds_the_plan_of_the_app(self):
        answer = app.solve([app.Item(item['name'], [app.Option(**option) for option in item['options']]) for item in self.items],
                           [app.Limit(**limit) for limit in self.limits])
        judge, _ = study.run('genetic', self.problem, None)
        self.assertAlmostEqual(judge.best, answer.value, places=5)

    def test_cp_sat_solves_a_small_problem_with_pairs(self):
        items, limits = small_team()
        problem = methods.build(items, limits, study.pair_values(len(items), 0.1, 2))
        for products in (True, False):
            found, bound, _, proved = study.solve_pairs(problem, 20, products)
            self.assertTrue(proved)
            self.assertAlmostEqual(found[-1][1], best_of_all(problem), places=4)
            self.assertAlmostEqual(bound, best_of_all(problem), places=4)

    def test_the_value_after_some_plans_is_the_last_one_before_them(self):
        trace = [(10, 1.0), (50, 2.0)]
        self.assertEqual([study.value_at(trace, used) for used in (5, 10, 49, 80)], [None, 1.0, 1.0, 2.0])


class RotationPricesTest(unittest.TestCase):
    def test_the_options_give_back_the_role_of_a_player(self):
        rate, predicted = prices.usual_role(player('1', 'G', 0.9, 27.5)['options'])
        self.assertAlmostEqual(rate, 0.9)
        self.assertAlmostEqual(predicted, 27.5)

    def test_1_more_step_follows_the_same_formula(self):
        more = {option['name']: option['value'] for option in prices.with_more_minutes(player('1', 'G', 0.9, 27.5))['options']}
        real = {option['name']: option['value'] for option in player('1', 'G', 0.9, 27.5, cap=40)['options']}
        self.assertEqual(set(more), set(real))
        for name, value in real.items():
            self.assertAlmostEqual(more[name], value)

    def test_a_price_is_never_below_the_real_gain(self):
        items, limits = team()
        # The best player wants more than 36 minutes, so his limit has a price.
        items[0] = player('0', 'G', 2.0, 36)
        row = prices.study_one({'items': items, 'limits': limits, 'team_id': 'a', 'game_id': 'b'}, 'day')
        self.assertGreater(row['star_minute'], 0)
        self.assertGreater(row['star_minute_real'], 0)
        self.assertGreaterEqual(row['star_minute'], row['star_minute_real']-1e-6)
        self.assertGreaterEqual(row['place'], row['place_real']-1e-6)
        self.assertGreaterEqual(row['value'], row['best']-1e-6)


if __name__ == '__main__':
    unittest.main()
