"""Solve the same minutes plans with CP-SAT and with the genetic algorithm of the app, and compare value and time.

Write the problems first, from the backend folder: python src/study_plans.py --problems problems.json
Then run from the repository root: python scripts/compare_solvers.py problems.json reports/solvers

The genetic algorithm runs from decisions/src, inside this process, so both times leave out the network.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from time import perf_counter

from ortools.sat.python import cp_model

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'decisions'/'src'))
from genetic_algorithm import Item, Limit, Option, solve  # noqa: E402

# CP-SAT needs whole numbers, so a value is counted in units of 0.000001.
SCALE = 1_000_000
# A smaller gap is rounding and not a worse plan.
SAME = 0.0001


def solve_cp_sat(items, limits, seconds=60.0):
    """Return the best value, the time in seconds and whether CP-SAT proved that it is the best."""
    started = perf_counter()
    model = cp_model.CpModel()
    chosen, uses = [], {limit['resource']: [] for limit in limits}
    for item in items:
        variables = [model.new_bool_var(f"{item['name']} {option['name']}") for option in item['options']]
        model.add_exactly_one(variables)
        for variable, option in zip(variables, item['options']):
            chosen.append((variable, option['value']))
            for resource, amount in option['uses'].items():
                if resource in uses:
                    uses[resource].append(amount*variable)
    for limit in limits:
        model.add_linear_constraint(sum(uses[limit['resource']]), limit['lower'], limit['upper'])
    model.maximize(sum(round(value*SCALE)*variable for variable, value in chosen))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 42
    solver.parameters.max_time_in_seconds = seconds
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None, perf_counter()-started, status == cp_model.INFEASIBLE
    value = sum(value for variable, value in chosen if solver.value(variable))
    return value, perf_counter()-started, status == cp_model.OPTIMAL


def solve_genetic(items, limits):
    """Return the value of the genetic algorithm with its local search (None without a plan) and the time."""
    started = perf_counter()
    result = solve([Item(item['name'], [Option(**option) for option in item['options']]) for item in items],
                   [Limit(**limit) for limit in limits])
    return result.value if result.feasible else None, perf_counter()-started


def summary(rows):
    solved = [row for row in rows if row['cp_sat'] is not None]
    found = [row for row in solved if row['genetic'] is not None]
    gaps = [100*(row['cp_sat']-row['genetic'])/row['cp_sat'] for row in found]
    return {
        'problems': len(rows),
        # Problems with no plan at all, for example 7 players of whom 4 played the day before.
        'impossible': sum(row['cp_sat'] is None and row['proved'] for row in rows),
        'plans': len(solved),
        'cp_sat_proved': sum(row['proved'] for row in rows),
        'genetic_without_plan': len(solved)-len(found),
        'genetic_same_value': sum(gap < SAME for gap in gaps),
        'mean_gap_percent': statistics.mean(gaps),
        'worst_gap_percent': max(gaps),
        'cp_sat_median_seconds': statistics.median(row['cp_sat_seconds'] for row in rows),
        'cp_sat_worst_seconds': max(row['cp_sat_seconds'] for row in rows),
        'genetic_median_seconds': statistics.median(row['genetic_seconds'] for row in rows),
        'genetic_worst_seconds': max(row['genetic_seconds'] for row in rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('problems', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f'{args.output} exists. Choose a new folder.')
    rows = []
    for problem in json.loads(args.problems.read_text()):
        value, seconds, proved = solve_cp_sat(problem['items'], problem['limits'])
        genetic, genetic_seconds = solve_genetic(problem['items'], problem['limits'])
        rows.append({**{key: problem[key] for key in ('team_id', 'game_id', 'players', 'most')},
                     'cp_sat': value, 'cp_sat_seconds': seconds, 'proved': proved,
                     'genetic': genetic, 'genetic_seconds': genetic_seconds})
    groups = sorted({(row['players'], row['most']) for row in rows})
    metrics = {'all': summary(rows),
               'by_limits': [{'most_players': players, 'most_minutes': most,
                              **summary([row for row in rows if (row['players'], row['most']) == (players, most)])}
                             for players, most in groups]}
    args.output.mkdir(parents=True)
    (args.output/'plans.json').write_text(json.dumps(rows, indent=1)+'\n')
    (args.output/'metrics.json').write_text(json.dumps(metrics, indent=2)+'\n')
    print(json.dumps(metrics, indent=2))


if __name__ == '__main__':
    main()
