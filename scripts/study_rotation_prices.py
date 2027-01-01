"""Find what 1 more minute of the star or 1 more place in the rotation is worth, and check it with new plans.

Write the problems first (see scripts/study_search_methods.py), then run from the repository root:
python scripts/study_rotation_prices.py problems_2024.json reports/rotation_prices

A linear program that may split a player between options gives the shadow price of each limit. The exact plan with the
looser limit gives the real change of the plan score.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from statistics import mean, median

import numpy as np
from scipy.optimize import linprog

sys.path.insert(0, str(Path(__file__).resolve().parent))
from search_methods import STEP, build, exact_value  # noqa: E402
from study_search_methods import additive_plan, game_days, interval, read_problems  # noqa: E402

SIZE = (10, 36)
# The sizes of the limits in the check of the linear program.
ALL_SIZES = ((7, 36), (8, 36), (10, 28), (10, 36), (12, 36))
MINUTES, PLAYERS = 0, 1
# More steps than any player can play, so the limit of the star is off.
GAME_STEPS = 12
# A smaller price or gain is rounding.
ZERO = 1e-6


def role_of(name):
    """Return the role and the minutes of an option, for example ('start_G', 20)."""
    role, _, minutes = name.rpartition('_')
    return (role, int(minutes)) if role else (name, 0)


def usual_role(options):
    """Return (value of a minute, predicted minutes) of a player, from the values of his options without a start.

    The value of m minutes is rate*m - cost*(m-predicted)**2, and the bench is m = 0.
    """
    values = {role_of(option['name'])[1]: option['value'] for option in options
              if role_of(option['name'])[0] in ('play', 'bench')}
    zero, two, three = values[0], values[2*STEP], values[3*STEP]
    # 3 points give the curve a*m**2 + b*m + zero, with a = -cost, b = rate+2*cost*predicted, zero = -cost*predicted**2.
    a = ((three-zero)/(3*STEP)-(two-zero)/(2*STEP))/STEP
    b = (two-zero)/(2*STEP)-a*2*STEP
    predicted = (max(zero/a, 0))**0.5
    return b+2*a*predicted, predicted


def star_of(items):
    """Return the position of the player with the most predicted production."""
    production = []
    for item in items:
        # A player who is out has only the bench.
        rate, predicted = usual_role(item['options']) if len(item['options']) > 1 else (0, 0)
        production.append(rate*predicted)
    return int(np.argmax(production))


def with_more_minutes(item):
    """Return the item with 1 more step of minutes in each role. The value is a parabola, so 3 values give the next one."""
    roles = {}
    for option in item['options']:
        roles.setdefault(role_of(option['name'])[0], []).append(option)
    added = []
    for role, options in roles.items():
        if role != 'bench':
            first, second, third = options[-3:]
            most = third['uses']['minutes']+STEP
            added.append({'name': f'{role}_{most}', 'uses': {**third['uses'], 'minutes': most},
                          'value': 3*third['value']-3*second['value']+first['value']})
    return {**item, 'options': item['options']+added}


def linear_prices(problem, star, cap):
    """Solve the linear program. Return its value, and the price of 1 minute of the star, 1 place and 1 game minute."""
    choices = [(item, option) for item, size in enumerate(problem.sizes) for option in range(size)]
    items = np.array([item for item, _ in choices])
    uses = np.array([problem.uses[choice] for choice in choices])
    one_each = (items[None] == np.arange(len(problem.sizes))[:, None]).astype(float)
    exact = problem.lower == problem.upper
    above = [uses[:, PLAYERS], uses[:, MINUTES]*(items == star), -uses[:, PLAYERS]]
    answer = linprog(-np.array([problem.values[choice] for choice in choices]), method='highs', bounds=(0, None),
                     A_eq=np.vstack([one_each, uses[:, exact].T]),
                     b_eq=np.concatenate([np.ones(len(one_each)), problem.lower[exact]]),
                     A_ub=np.array(above), b_ub=[problem.upper[PLAYERS], cap, -problem.lower[PLAYERS]])
    if answer.status != 0:
        return None
    place, star_minute, _ = -answer.ineqlin.marginals
    return {'value': -answer.fun, 'whole': bool(np.all((answer.x < ZERO) | (answer.x > 1-ZERO))),
            'star_minute': star_minute, 'place': place,
            'game_minute': -answer.eqlin.marginals[len(one_each)]}


def production(items, limits):
    """Return the value of the best plan before the cost of the moved minutes: production, plus the margin term."""
    plan = additive_plan({'items': items, 'limits': limits})
    return sum(usual_role(item['options'])[0]*role_of(item['options'][option]['name'])[1]
               for item, option in zip(items, plan) if len(item['options']) > 1)


def study_one(problem, day):
    """Compare the 2 prices of a problem with the exact plans under looser limits."""
    items, limits = problem['items'], problem['limits']
    best = exact_value(build(items, limits))
    if best is None:
        return None
    star = star_of(items)
    cap = max(role_of(option['name'])[1] for option in items[star]['options'])
    looser = [with_more_minutes(item) if number == star else item for number, item in enumerate(items)]
    prices = linear_prices(build(looser, limits), star, cap)
    one_place = [{**limit, 'upper': limit['upper']+1} if limit['resource'] == 'players' else limit for limit in limits]
    return {'team_id': problem['team_id'], 'game_id': problem['game_id'], 'day': day, 'cap': cap, 'best': best, **prices,
            'star_minute_real': (exact_value(build(looser, limits))-best)/STEP,
            'place_real': exact_value(build(items, one_place))-best,
            'star_minute_production': (production(looser, limits)-production(items, limits))/STEP,
            'place_production': production(items, one_place)-production(items, limits)}


def check_linear_program(problems):
    """Count how often the linear program splits nobody, for each size of the limits, and its gap to the best plan."""
    rows = []
    for problem in problems:
        kept = build(problem['items'], problem['limits'])
        best = exact_value(kept)
        answer = linear_prices(kept, 0, STEP*GAME_STEPS)
        if best is None or answer is None:
            rows.append({'size': (problem['players'], problem['most']), 'agree': best is None and answer is None})
        else:
            rows.append({'size': (problem['players'], problem['most']), 'agree': True, 'whole': answer['whole'],
                         'gap': 100*(answer['value']-best)/best})
    result = []
    for size in ALL_SIZES:
        some = [row for row in rows if row['size'] == size]
        plans = [row for row in some if 'gap' in row]
        result.append({'most_players': size[0], 'most_minutes': size[1], 'problems': len(some), 'plans': len(plans),
                       'agree_on_no_plan': all(row['agree'] for row in some), 'whole': sum(row['whole'] for row in plans),
                       'worst_gap_percent': max(row['gap'] for row in plans)})
    return result


def summary(rows):
    def pair(price, real):
        errors = [row[price]-row[real] for row in rows]
        both = np.array([[row[price], row[real]] for row in rows])
        return {
            'price': interval(rows, lambda some: mean(row[price] for row in some)),
            'real': interval(rows, lambda some: mean(row[real] for row in some)),
            'price_above_zero': mean(int(row[price] > ZERO) for row in rows),
            'real_above_zero': mean(int(row[real] > ZERO) for row in rows),
            'same_sign': mean(int((row[price] > ZERO) == (row[real] > ZERO)) for row in rows),
            'mean_absolute_error': mean(abs(error) for error in errors),
            'correlation': float(np.corrcoef(both.T)[0, 1]) if both.std(axis=0).min() > 0 else None,
            'largest_real': max(row[real] for row in rows)}

    return {'problems': len(rows), 'star_minute': pair('star_minute', 'star_minute_real'),
            'place': pair('place', 'place_real'),
            'star_minute_production': interval(rows, lambda some: mean(row['star_minute_production'] for row in some)),
            'place_production': interval(rows, lambda some: mean(row['place_production'] for row in some)),
            'median_game_minute': median(row['game_minute'] for row in rows),
            'mean_gap_of_the_linear_program_percent': mean(100*(row['value']-row['best'])/row['best'] for row in rows),
            'largest_gap_of_the_linear_program_percent': max(100*(row['value']-row['best'])/row['best'] for row in rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('problems', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f'{args.output} exists. Choose a new folder.')
    days = game_days()
    rows = [study_one(problem, days[problem['game_id']]) for problem in read_problems(args.problems, sizes=(SIZE,))]
    rows = [row for row in rows if row is not None]
    result = {**summary(rows), 'linear_program': check_linear_program(read_problems(args.problems, sizes=ALL_SIZES))}
    args.output.mkdir(parents=True)
    (args.output/'metrics.json').write_text(json.dumps({**result, 'rows': rows}, indent=1)+'\n')
    print(json.dumps(result, indent=1))


if __name__ == '__main__':
    main()
