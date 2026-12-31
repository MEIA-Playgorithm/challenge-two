"""Compare search methods on the plan problems of real games, and save the results in a folder of reports/.

Write the problems first, from the backend folder, for 2023-24 (tuning), 2024-25 (checks) and 2025-26 (the last test):
  python src/study_plans.py --season 2023 --problems problems_2023.json
Then run each part from the repository root. A part writes 1 file and never replaces it:
  python scripts/study_search_methods.py tune problems_2023.json reports/search_methods
  python scripts/study_search_methods.py compare problems_2024.json reports/search_methods
  python scripts/study_search_methods.py ablate problems_2024.json reports/search_methods
  python scripts/study_search_methods.py pairs problems_2024.json reports/search_methods
  python scripts/study_search_methods.py test problems_2025.json reports/search_methods
compare and test read the settings that tune chose. test --times 10 gives the other methods 10 times our budget.
A part takes 1 to 8 minutes with 2 processes.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import replace
from itertools import product
from multiprocessing import Pool
from pathlib import Path
from statistics import mean, median
from time import perf_counter, process_time

import numpy as np
from ortools.sat.python import cp_model

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_solvers import SAME, SCALE, solve_cp_sat  # noqa: E402
from search_methods import (  # noqa: E402
    GAME, METHODS, STEP, BudgetSpent, Genetic, Judge, build, exact_value, genetic_algorithm, local_search,
)

GAMES = Path(__file__).resolve().parents[1]/'data'/'processed'/'games.csv'
WORKERS = 2
SEED = 42
DRAWS = 2000
# (most players, most minutes of a player). The app uses 10 players and 36 minutes by default.
SIZES = ((10, 36), (12, 36))
GAMES_USED = 30
ABLATION_SEEDS = (42, 43)
TUNING_GAMES = 6
TUNING_BUDGET = 150000
CHECKPOINTS = (500, 1000, 2000, 5000, 10000, 20000, 50000, 100000, 200000)
SETTINGS = {
    'hill_climbing': [{'patience': patience} for patience in (1000, 5000, 20000)],
    'simulated_annealing': [{'hot': hot, 'cold': cold} for hot, cold in product((0.03, 0.1), (0.001, 0.0001))],
    'tabu': [{'candidates': count, 'tenure': tenure} for count, tenure in product((500, 2000), (10, 50))],
    # The number of runs that share the budget, for the genetic algorithm without its local search.
    'genetic': [{'runs': runs} for runs in (1, 3)],
}
PARTS = {'all parts': {}, 'no crossover': {'crossover': False}, 'no mutation': {'mutation': 0.0},
         'no elitism': {'elites': 0}, 'no selection': {'tournament': 1}, 'random plans only': {'generations': 1}}
# The spread of the value of a pair, in production for each shared minute. A player makes about 0.9 in a minute.
PAIR_SPREADS = (0.03, 0.1)
PAIR_GAMES = 12
PAIR_SECONDS = 30.0
PAIR_MARKS = (1.0, 5.0)
PAIR_BUDGET = 300000
# CP-SAT rounds the value of each pair, so 2 equal plans can differ by this gap, in percent.
PAIR_SAME = 0.001


def read_problems(path, sizes=SIZES, games=None):
    """Return the problems of these sizes, for the first games of the file or for all of them."""
    problems = [problem for problem in json.loads(path.read_text()) if (problem['players'], problem['most']) in sizes]
    kept = list(dict.fromkeys((problem['team_id'], problem['game_id']) for problem in problems))[:games]
    return [problem for problem in problems if (problem['team_id'], problem['game_id']) in set(kept)]


def game_days():
    with GAMES.open(newline='') as file:
        return {row['game_id']: row['game_date'][:10] for row in csv.DictReader(file)}


def run(method, problem, budget, seed=SEED, **settings):
    """Run a method and return its judge and its processor time in seconds. Other programs do not change this time."""
    judge = Judge(budget)
    started = process_time()
    try:
        METHODS[method](problem, judge, seed, **settings)
    except BudgetSpent:
        pass
    return judge, process_time()-started


def full_runs(budget, runs):
    """Return a genetic algorithm without local search that spends the whole budget."""
    return Genetic(runs=runs, generations=budget//(runs*200)+1, local=False)


def settings_of(method, settings, budget):
    return {'parts': full_runs(budget, settings['runs'])} if method == 'genetic' else settings


def gap(best, value):
    """Return how far a value is below the best one, in percent, or None without a plan."""
    return None if value is None else max(0.0, 100*(best-value)/best)


def value_at(trace, used):
    """Return the best value after this number of scored plans, or None."""
    return next((value for count, value in reversed(trace) if count <= used), None)


def interval(rows, statistic):
    """Return the statistic of the rows and its 95% interval, from random draws of game days."""
    days = {}
    for row in rows:
        days.setdefault(row['day'], []).append(row)
    groups = list(days.values())
    rng = np.random.default_rng(SEED)
    draws = [statistic([row for index in rng.integers(len(groups), size=len(groups)) for row in groups[index]])
             for _ in range(DRAWS)]
    return [statistic(rows), *np.quantile(draws, (0.025, 0.975)).tolist()]


def summary(rows, same=SAME):
    """Return the scores of 1 method. Each row holds gap, plans, seconds and day. The gaps leave out rows with no plan."""
    found = [row['gap'] for row in rows if row['gap'] is not None]
    return {
        'problems': len(rows),
        'plan_found': len(found)/len(rows),
        'solved': interval(rows, lambda some: mean(int(row['gap'] is not None and row['gap'] < same) for row in some)),
        'mean_gap': interval([row for row in rows if row['gap'] is not None],
                             lambda some: mean(row['gap'] for row in some)) if found else None,
        'worst_gap': max(found, default=None),
        'median_plans_scored': median(row['plans'] for row in rows),
        'median_seconds': median(row['seconds'] for row in rows),
    }


def tune_one(problem):
    kept = build(problem['items'], problem['limits'])
    best = exact_value(kept)
    if best is None:
        return []
    budget = min(TUNING_BUDGET, run('genetic', kept, None)[0].used)
    rows = []
    for method, choices in SETTINGS.items():
        for number, settings in enumerate(choices):
            judge, _ = run(method, kept, budget, **settings_of(method, settings, budget))
            rows.append({'method': method, 'number': number, 'gap': gap(best, judge.best)})
    return rows


def tune(problems, output, pool):
    """Choose the setting of each method with the smallest mean gap. A problem with no plan counts as a gap of 100%."""
    del output
    rows = [row for part in pool.imap(tune_one, problems) for row in part]
    tried, chosen = {}, {}
    for method, choices in SETTINGS.items():
        scores = [mean(100.0 if row['gap'] is None else row['gap'] for row in rows
                       if (row['method'], row['number']) == (method, number)) for number in range(len(choices))]
        tried[method] = [{**settings, 'mean_gap': score} for settings, score in zip(choices, scores)]
        chosen[method] = choices[int(np.argmin(scores))]
    return {'problems': len(problems), 'chosen': chosen, 'tried': tried}


def compare_one(work):
    problem, chosen, day, times = work
    kept = build(problem['items'], problem['limits'])
    started = process_time()
    best = exact_value(kept)
    exact_seconds = process_time()-started
    if best is None:
        return None
    started = process_time()
    cp_sat, _, _ = solve_cp_sat(problem['items'], problem['limits'])
    cp_seconds = process_time()-started
    ours, seconds = run('genetic', kept, None)
    budget = ours.used*times
    runs = {'genetic_with_local_search': (ours, seconds)}
    for method in METHODS:
        name = 'genetic_without_local_search' if method == 'genetic' else method
        runs[name] = run(method, kept, budget, **settings_of(method, chosen.get(method, {}), budget))
    marks = [mark for mark in CHECKPOINTS if mark < budget]+[budget]
    methods = {name: {'gap': gap(best, judge.best), 'plans': judge.used, 'seconds': seconds,
                      'curve': [gap(best, value_at(judge.trace, mark)) for mark in marks]}
               for name, (judge, seconds) in runs.items()}
    return {'team_id': problem['team_id'], 'game_id': problem['game_id'], 'day': day, 'players': problem['players'],
            'budget': budget, 'best': best, 'exact_seconds': exact_seconds, 'cp_sat_gap': gap(best, cp_sat),
            'cp_sat_seconds': cp_seconds, 'marks': marks, 'methods': methods}


def curve(rows, name):
    """Return, after each number of scored plans, the share with a plan, the share solved and the median gap."""
    points = []
    for number, mark in enumerate(CHECKPOINTS):
        # A search with a smaller budget keeps its last value.
        gaps = [row['methods'][name]['curve'][min(number, len(row['marks'])-1)] for row in rows]
        found = [value for value in gaps if value is not None]
        points.append({'plans_scored': mark, 'plan_found': len(found)/len(gaps),
                       'solved': mean(int(value is not None and value < SAME) for value in gaps),
                       'median_gap': median(found) if found else None})
    return points


def compare(problems, output, pool, times=1):
    """Compare every method with the budget that our genetic algorithm uses in the same problem, or times that budget."""
    chosen = json.loads((output/'tuning.json').read_text())['chosen']
    days = game_days()
    work = [(problem, chosen, days[problem['game_id']], times) for problem in problems]
    rows = [row for row in pool.imap(compare_one, work) if row is not None]
    names = list(rows[0]['methods'])

    def scores(some):
        return {name: summary([{**row['methods'][name], 'day': row['day']} for row in some]) for name in names}

    ours = 'genetic_with_local_search'

    def solved(row, name):
        value = row['methods'][name]['gap']
        return value is not None and value < SAME

    return {
        'settings': chosen, 'problems': len(problems), 'without_plan': len(problems)-len(rows),
        'median_budget': median(row['budget'] for row in rows),
        'exact': {'median_seconds': median(row['exact_seconds'] for row in rows),
                  'cp_sat_median_seconds': median(row['cp_sat_seconds'] for row in rows),
                  'cp_sat_worst_gap': max(row['cp_sat_gap'] for row in rows)},
        'all': scores(rows),
        'by_players': {str(size): scores([row for row in rows if row['players'] == size])
                       for size in sorted({row['players'] for row in rows})},
        # The share of problems that our genetic algorithm solves minus the share of the other method.
        'ours_minus_other': {name: interval(rows, lambda some, name=name: mean(
            solved(row, ours)-solved(row, name) for row in some)) for name in names if name != ours},
        'curves': {name: curve(rows, name) for name in names},
        'rows': [{key: value for key, value in row.items() if key != 'marks'} for row in rows]}


def ablate_one(work):
    problem, day = work
    kept = build(problem['items'], problem['limits'])
    best = exact_value(kept)
    if best is None:
        return []
    rows = []
    for (name, changes), local, seed in product(PARTS.items(), (True, False), ABLATION_SEEDS):
        judge, seconds = run('genetic', kept, None, seed, parts=replace(Genetic(), local=local, **changes))
        rows.append({'name': name, 'local': local, 'day': day, 'gap': gap(best, judge.best), 'plans': judge.used,
                     'seconds': seconds})
    return rows


def ablate(problems, output, pool):
    """Switch off 1 part of the genetic algorithm at a time, with the runs and generations of the app.

    Each problem counts once for each seed.
    """
    del output
    days = game_days()
    work = [(problem, days[problem['game_id']]) for problem in problems]
    rows = [row for part in pool.imap(ablate_one, work) for row in part]
    return {('with' if local else 'without')+' local search': {
        name: summary([row for row in rows if (row['name'], row['local']) == (name, local)]) for name in PARTS}
        for local in (True, False)}


class Progress(cp_model.CpSolverSolutionCallback):
    """Keep the time and the value of each better plan of CP-SAT."""

    def __init__(self):
        super().__init__()
        self.found, self.started = [], process_time()

    def on_solution_callback(self):
        self.found.append((process_time()-self.started, self.objective_value/SCALE))


def solve_pairs(problem, seconds, products=True):
    """Solve a problem with pairs in CP-SAT. Return its better plans (seconds, value), its bound and its time.

    A product of 2 whole numbers replaces the value of a pair. With products False, each number of minutes of the first
    player has its own rule for the product instead.
    """
    model = cp_model.CpModel()
    chosen = [[model.new_bool_var(f'{item} {name}') for name in names] for item, names in enumerate(problem.names)]
    for variables in chosen:
        model.add_exactly_one(variables)
    for number, (lower, upper) in enumerate(zip(problem.lower, problem.upper)):
        model.add_linear_constraint(sum(int(problem.uses[item, option, number])*variable for item, row in enumerate(chosen)
                                        for option, variable in enumerate(row)), int(lower), int(upper))
    terms = [round(problem.values[item, option]*SCALE)*variable for item, row in enumerate(chosen)
             for option, variable in enumerate(row)]
    steps = []
    for item, row in enumerate(chosen):
        amounts = (problem.uses[item, :len(row), 0]//STEP).astype(int).tolist()
        blocks = model.new_int_var(0, max(amounts), f'blocks {item}')
        model.add(blocks == sum(amount*variable for amount, variable in zip(amounts, row)))
        steps.append((blocks, amounts))
    for first, second in ((i, j) for i in range(len(steps)) for j in range(i)):
        (a, a_amounts), (b, b_amounts) = steps[first], steps[second]
        if not max(a_amounts) or not max(b_amounts):
            continue
        shared = model.new_int_var(0, max(a_amounts)*max(b_amounts), f'shared {first} {second}')
        if products:
            model.add_multiplication_equality(shared, [a, b])
        else:
            for option, amount in enumerate(a_amounts):
                model.add(shared == amount*b).only_enforce_if(chosen[first][option])
        terms.append(round(problem.pairs[first, second]*STEP*STEP/GAME*SCALE)*shared)
    model.maximize(sum(terms))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = SEED
    # The limit is in real time, and other programs can use the processor. The marks below use processor time.
    solver.parameters.max_time_in_seconds = seconds
    progress = Progress()
    started = process_time()
    status = solver.solve(model, progress)
    return progress.found, solver.best_objective_bound/SCALE, process_time()-started, status == cp_model.OPTIMAL


def pair_values(players, spread, seed):
    """Return a random value of each pair of players: a test of the search, and not a fact about the players."""
    drawn = np.triu(np.random.default_rng(seed).normal(0, spread, (players, players)), 1)
    return drawn+drawn.T


def pairs_one(work):
    problem, chosen, day, spread, number = work
    plain = build(problem['items'], problem['limits'])
    kept = replace(plain, pairs=pair_values(len(plain.names), spread, SEED+number))
    if exact_value(plain) is None:
        return None
    found, bound, solver_seconds, proved = solve_pairs(kept, PAIR_SECONDS)
    ours, seconds = run('genetic', kept, None)
    runs = {'genetic_with_local_search': (ours, seconds)}
    runs['simulated_annealing'] = run('simulated_annealing', kept, min(PAIR_BUDGET, ours.used),
                                      **chosen['simulated_annealing'])
    runs['local'] = run('local', kept, ours.used)
    # The best plan without the pairs, then the local search with them.
    started = process_time()
    judge = Judge()
    first = additive_plan(problem)
    additive_seconds = process_time()-started
    alone = float(kept.score(first[None])[0][0])
    local_search(kept, judge, first)
    runs['additive_best_then_local_search'] = (judge, process_time()-started)
    values = {name: judge.best if judge.best is not None else alone for name, (judge, _) in runs.items()}
    values['additive_best'] = alone
    times = {name: seconds for name, (_, seconds) in runs.items()}
    times['additive_best'] = additive_seconds
    for mark in PAIR_MARKS:
        values[f'cp_sat_{mark:.0f}_seconds'] = value_at(found, mark)
        times[f'cp_sat_{mark:.0f}_seconds'] = min(mark, solver_seconds)
    values['cp_sat_to_the_end'] = found[-1][1] if found else None
    times['cp_sat_to_the_end'] = solver_seconds
    best = max(value for value in values.values() if value is not None)
    return {'team_id': problem['team_id'], 'game_id': problem['game_id'], 'day': day, 'players': problem['players'],
            'spread': spread, 'plans': ours.used, 'proved': proved, 'solver_seconds': solver_seconds, 'best': best,
            'bound_gap': 100*(bound-best)/best,
            'methods': {name: {'gap': gap(best, value), 'plans': runs[name][0].used if name in runs else 0,
                               'seconds': times[name]} for name, value in values.items()}}


def additive_plan(problem):
    """Return the best plan without the pairs, from CP-SAT, as option numbers."""
    model = cp_model.CpModel()
    chosen = [[model.new_bool_var('') for _ in item['options']] for item in problem['items']]
    for variables in chosen:
        model.add_exactly_one(variables)
    every = [(variable, option) for item, row in zip(problem['items'], chosen)
             for option, variable in zip(item['options'], row)]
    for limit in problem['limits']:
        model.add_linear_constraint(sum(option['uses'].get(limit['resource'], 0)*variable for variable, option in every),
                                    limit['lower'], limit['upper'])
    model.maximize(sum(round(option['value']*SCALE)*variable for variable, option in every))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.solve(model)
    return np.array([next(number for number, variable in enumerate(row) if solver.value(variable)) for row in chosen])


def pairs(problems, output, pool):
    """Add a value for each pair of players who share the court. The value of the plan is then no sum over the players."""
    chosen = json.loads((output/'tuning.json').read_text())['chosen']
    days = game_days()
    work = [(problem, chosen, days[problem['game_id']], spread, number) for spread in PAIR_SPREADS
            for number, problem in enumerate(problems)]
    rows = [row for row in pool.imap(pairs_one, work) if row is not None]
    result = {}
    for spread in PAIR_SPREADS:
        some = [row for row in rows if row['spread'] == spread]
        names = list(some[0]['methods'])
        ours, other = 'genetic_with_local_search', 'cp_sat_to_the_end'
        result[str(spread)] = {
            'problems': len(some), 'cp_sat_proved': sum(row['proved'] for row in some),
            'cp_sat_median_seconds': median(row['solver_seconds'] for row in some),
            'median_bound_gap': median(row['bound_gap'] for row in some),
            'methods': {name: summary([{**row['methods'][name], 'day': row['day']} for row in some], PAIR_SAME)
                        for name in names},
            'cp_sat_gap_minus_ours': interval(some, lambda part: mean(
                row['methods'][other]['gap']-row['methods'][ours]['gap'] for row in part))}
    return {'by_spread': result, 'rows': rows}


FILES = {'tune': ('tuning.json', tune), 'compare': ('validation.json', compare), 'ablate': ('ablation.json', ablate),
         'pairs': ('pairs.json', pairs), 'test': ('test.json', compare)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('part', choices=FILES)
    parser.add_argument('problems', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=WORKERS)
    parser.add_argument('--times', type=int, default=1, help='give the other methods this many times our budget (test)')
    args = parser.parse_args()
    if args.times != 1 and args.part != 'test':
        parser.error('--times works only with test')
    name, study = FILES[args.part]
    if args.times != 1:
        name = f'test_{args.times}_times_the_budget.json'
    if (args.output/name).exists():
        parser.error(f'{args.output/name} exists. Choose a new folder.')
    if args.part == 'tune':
        problems = read_problems(args.problems, games=TUNING_GAMES)
    elif args.part == 'pairs':
        problems = read_problems(args.problems, sizes=((10, 36),), games=PAIR_GAMES)
    else:
        problems = read_problems(args.problems, games=GAMES_USED)
    started = perf_counter()
    with Pool(args.workers) as pool:
        result = study(problems, args.output, pool, args.times) if args.times != 1 else study(problems, args.output, pool)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output/name).write_text(json.dumps(result, indent=1)+'\n')
    shown = {key: value for key, value in result.items() if key not in ('rows', 'curves', 'by_players')}
    print(json.dumps(shown, indent=1))
    print(f'{perf_counter()-started:.0f} seconds')


if __name__ == '__main__':
    main()
