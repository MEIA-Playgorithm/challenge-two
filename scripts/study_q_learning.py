"""Learn by experience when the starters can rest, and compare it with the exact solution of the closing problem.

Run from the repository root: python scripts/study_q_learning.py reports/q_learning_new
The problem is the MDP of docs/CLOSING.md: 6 steps of 2 minutes, a lead from -60 to 60, and play or rest.
Part 1 runs tabular Q-learning on games simulated from the learned transitions. Part 2 learns only from the real logged
moves, with no transition model. The settings are chosen on seasons up to 2024-25. The season 2025-26 scores the final
choice once. The run uses 2 processes and takes 8 to 15 minutes on a busy computer. Read docs/Q_LEARNING.md.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study_closing as closing  # noqa: E402
from study_game_data import read_table  # noqa: E402

PLAY, REST = 0, 1
STEPS, LEADS = closing.QUARTER_STEPS, len(closing.MARGINS)
COUNTS = np.arange(closing.FIVE+1)
PRICE_NAME = 'careful'  # The price that the app uses first.
DISCOUNTS = (0.9, 0.95, 0.99, 1.0)
# A learning rate is a constant, or 'decay': 1 / visits^0.7 of the state and action.
RATES = (0.1, 0.01, 'decay')
DECAY_POWER = 0.7
# The chance of a random action: at the first episode and at the last one.
EXPLORATIONS = {'10%': (0.1, 0.1), '30%': (0.3, 0.3), '100% to 5%': (1.0, 0.05)}
CHECKPOINTS = (1_000, 10_000, 100_000, 1_000_000)
LONG_CHECKPOINTS = (*CHECKPOINTS, 3_000_000, 10_000_000)
SEEDS = range(5)
# The offline candidates: the leads that share 1 cell of the table, and the fewest real moves for an action to count.
WIDTHS, LEAST_MOVES = (1, 3, 5), (1, 10, 30)
ROLLING_SEASONS = (2022, 2023, 2024)
BOOTSTRAP = 500
SIMULATED_LOGS = 10
# A test with 5% false alarms that finds a real difference 80% of the time.
NEEDED_Z = 1.96+0.84


@dataclass(frozen=True)
class Problem:
    """The MDP. chances[step][action] is a matrix from lead to next lead, and costs[step][action] the price of it."""

    chances: list[list[np.ndarray]]
    costs: list[list[float]]
    end: np.ndarray


def closing_problem(model, price):
    matrices, chances, costs = closing.kernels(model), [], []
    for i in range(STEPS):
        mix = closing.usual_mix(model, i)
        chances.append([sum(mix[count]*matrices[i][count] for count in COUNTS), matrices[i][0]])
        costs.append([price*closing.STEP_MINUTES*float(mix @ COUNTS), 0.0])
    return Problem(chances, costs, closing.end_values())


# The exact solution.

def solve_exact(problem, gamma=1.0):
    """Return Q for each step, lead and action: the Bellman equation from the last step to the first."""
    steps = len(problem.chances)
    q, values = np.zeros((steps, len(problem.end), 2)), problem.end
    for i in reversed(range(steps)):
        # The win arrives with the last move, so the reward of the last step has no discount.
        weight = 1.0 if i == steps-1 else gamma
        for action in (PLAY, REST):
            q[i, :, action] = weight*(problem.chances[i][action] @ values)-problem.costs[i][action]
        values = q[i].max(axis=1)
    return q


def greedy(q):
    """Return True where the policy rests. Play wins a tie."""
    return q[..., REST] > q[..., PLAY]


def policy_values(problem, rest):
    """Return the exact value of a policy from each lead, without discount."""
    values = problem.end
    for i in reversed(range(len(rest))):
        play_value, rest_value = (problem.chances[i][a] @ values-problem.costs[i][a] for a in (PLAY, REST))
        values = np.where(rest[i], rest_value, play_value)
    return values


def visit_shares(problem, rest, start):
    """Return the chance of each lead at each step when the team follows a policy."""
    shares, now = [], start
    for i in range(len(rest)):
        shares.append(now)
        now = (now*~rest[i]) @ problem.chances[i][PLAY]+(now*rest[i]) @ problem.chances[i][REST]
    return np.array(shares)


def against_exact(problem, rest, start):
    """Return the value that a policy loses, in points of win chance, and the share of visits with the same action."""
    best = greedy(solve_exact(problem))
    gap = start @ (policy_values(problem, best)-policy_values(problem, rest))
    same = (visit_shares(problem, best, start)*(best == rest)).sum()/len(best)
    return {'value_gap_points': float(100*gap), 'same_action': float(same)}


# Part 1: Q-learning on simulated games.

def q_learning(problem, start, checkpoints, rate, exploration, seed, gamma=1.0):
    """Learn Q from 1 episode after another. Return a copy of Q after each number of episodes in checkpoints."""
    rng, steps, leads = random.Random(seed), len(problem.chances), len(problem.end)
    # The environment: the agent only sees the next lead and the reward that it gives.
    arrive = [[[np.cumsum(row).tolist() for row in matrix] for matrix in step] for step in problem.chances]
    first, end = np.cumsum(start).tolist(), problem.end.tolist()
    q = [[[0.0, 0.0] for _ in range(leads)] for _ in range(steps)]
    visits = [[[0, 0] for _ in range(leads)] for _ in range(steps)]
    copies, (high, low), episodes = {}, exploration, checkpoints[-1]
    for episode in range(1, episodes+1):
        epsilon = high+(low-high)*episode/episodes
        lead = min(bisect_right(first, rng.random()), leads-1)
        for i in range(steps):
            row = q[i][lead]
            if rng.random() < epsilon:
                action = PLAY if rng.random() < 0.5 else REST
            else:
                action = REST if row[REST] > row[PLAY] else PLAY
            following = min(bisect_right(arrive[i][action][lead], rng.random()), leads-1)
            reward = -problem.costs[i][action]
            if i == steps-1:
                target = reward+end[following]  # The end of the game: no future value.
            else:
                target = reward+gamma*max(q[i+1][following])
            visits[i][lead][action] += 1
            alpha = visits[i][lead][action]**-DECAY_POWER if rate == 'decay' else rate
            row[action] += alpha*(target-row[action])
            lead = following
        if episode in checkpoints:
            copies[episode] = np.array(q)
    return copies


def learning_run(job):
    problem, start, checkpoints, rate, exploration, seed = job
    copies = q_learning(problem, start, checkpoints, rate, EXPLORATIONS[exploration], seed)
    best = solve_exact(problem)
    result = []
    for episodes, q in copies.items():
        error = start @ np.abs(q[0].max(axis=1)-best[0].max(axis=1))
        result.append({'episodes': episodes, **against_exact(problem, greedy(q), start),
                       'start_value_error_points': float(100*error)})
    return result


def learning_curves(problem, start, checkpoints, settings):
    """Return the mean, the lowest and the highest score of the seeds after each number of episodes."""
    jobs = [(problem, start, checkpoints, rate, exploration, seed) for rate, exploration in settings for seed in SEEDS]
    with ProcessPoolExecutor(2) as pool:
        runs = list(pool.map(learning_run, jobs))
    curves = []
    for k, (rate, exploration) in enumerate(settings):
        seeds = runs[k*len(SEEDS):(k+1)*len(SEEDS)]
        curve = []
        for point in zip(*seeds):
            row = {'episodes': point[0]['episodes']}
            for key in ('value_gap_points', 'same_action', 'start_value_error_points'):
                values = [run[key] for run in point]
                row[key] = {'mean': float(np.mean(values)), 'low': min(values), 'high': max(values)}
            curve.append(row)
        curves.append({'rate': rate, 'exploration': exploration, 'curve': curve})
    return curves


def needed_visits(problem):
    """Return the visits of each action that show which one is better, when the next values are already known."""
    q = solve_exact(problem)
    needed = np.zeros(q.shape[:2])
    for i in range(len(q)):
        values = problem.end if i == len(q)-1 else q[i+1].max(axis=1)
        spread = sum(problem.chances[i][a] @ values**2-(problem.chances[i][a] @ values)**2 for a in (PLAY, REST))
        needed[i] = NEEDED_Z**2*np.maximum(spread, 0)/np.maximum((q[i, :, REST]-q[i, :, PLAY])**2, 1e-18)
    return needed


# Part 2: learn from the real games only.

def cell(lead, width):
    """Return the row of the table for a lead. Each row holds width leads, with 1 row in the middle around 0."""
    side = closing.MARGINS[-1]//width
    return np.clip(np.rint(np.asarray(lead)/width).astype(int), -side, side)+side


def logged_moves(rows, price, width):
    """Return the real moves: step, cell, action, reward, next cell and if the game ended.

    Rest is no starter on court.
    """
    rows = rows[rows.step.isin(closing.LAST_QUARTER)]
    step = rows.step.to_numpy(int)-closing.LAST_QUARTER[0]
    last, after = step == STEPS-1, rows.after.to_numpy()
    won = np.where(after > 0, 1.0, np.where(after == 0, 0.5, 0.0))
    reward = np.where(last, won, 0.0)-price*closing.STEP_MINUTES*rows.ours.to_numpy(float)
    return step, cell(rows.lead, width), np.where(rows.ours == 0, REST, PLAY), reward, cell(after, width), last


def move_counts(moves, width):
    step, now, action = moves[:3]
    counts = np.zeros((STEPS, 2*(closing.MARGINS[-1]//width)+1, 2), int)
    np.add.at(counts, (step, now, action), 1)
    return counts


def batch_q_learning(moves, width, least):
    """Replay the logged moves with the update of Q-learning, the last step of the quarter first.

    The next values are then complete before a move uses them. So 1 pass with a learning rate of 1 / visits gives the
    mean of the targets, and the order inside a step changes nothing. An action with fewer than least moves in a cell
    does not count, in the policy and in the target: its Q is a guess.
    """
    allowed = move_counts(moves, width) >= least
    usable, table = allowed.tolist(), np.zeros(allowed.shape).tolist()
    visits = np.zeros(allowed.shape, int).tolist()

    def best(i, row):
        known = [value for value, ok in zip(table[i][row], usable[i][row]) if ok]
        return max(known) if known else max(table[i][row])

    logged = sorted(zip(*(part.tolist() for part in moves)), key=lambda move: -move[0])
    for i, now, action, reward, following, last in logged:
        target = reward if last else reward+best(i+1, following)
        visits[i][now][action] += 1
        table[i][now][action] += (target-table[i][now][action])/visits[i][now][action]
    return np.array(table), allowed


def batch_policy(q, allowed, width):
    """Return the policy for each lead. With no evidence for rest, play. With evidence only for rest, rest."""
    rest = allowed[..., REST] & (~allowed[..., PLAY] | greedy(q))
    return rest[:, cell(closing.MARGINS, width)]


def learn_offline(rows, price, width, least):
    return batch_policy(*batch_q_learning(logged_moves(rows, price, width), width, least), width)


def season_model(learn, rows):
    """Return the moves of the lead in rows, with the value of a starter from the first quarters of learn."""
    first = learn[learn.step.isin(closing.FIRST_QUARTER)]
    return closing.learn_model(rows, float(closing.slope(first)))


def follow_rule(rest, coach):
    """Return the lineups of real coaches, except where the rule says rest."""
    return [np.where(rule[:, None], np.eye(len(COUNTS))[0], mix) for rule, mix in zip(rest, coach)]


def scores(model, rows, policies, price):
    """Return the win chance, the starter minutes and the value of each policy from the real leads of rows."""
    matrices, coach, index = closing.kernels(model), closing.coach_mix(rows), closing.starts(rows)
    result = {}
    for name, rest in policies.items():
        wins, minutes = closing.score_mix(matrices, follow_rule(rest, coach))
        win, minute = float(wins[index].mean()), float(minutes[index].mean())
        result[name] = {'win_chance': win, 'starter_minutes': minute, 'value_points': 100*(win-price*minute)}
    return result


def choose_offline(rows, price):
    """Score each candidate on 3 seasons, each time with only the seasons before it."""
    result = []
    for width in WIDTHS:
        for least in LEAST_MOVES:
            values = []
            for season in ROLLING_SEASONS:
                learn, check = rows[rows.season < season], rows[rows.season == season]
                policy = {'q': learn_offline(learn, price, width, least)}
                values.append(scores(season_model(learn, check), check, policy, price)['q']['value_points'])
            result.append({'width': width, 'least_moves': least, 'value_points': values,
                           'mean': float(np.mean(values))})
    return max(result, key=lambda row: row['mean']), result


def rested_before(rows):
    """Return if the team rested its starters in the step before, inside the last quarter."""
    last = rows.ours.eq(0) & rows.step.isin(closing.LAST_QUARTER)
    return set(zip(rows.game[last], rows.team[last], rows.step[last]+1))


def rest_chances(rows):
    """Return the chance that real coaches rest: for each choice before (play or rest), step and lead."""
    rows = rows[rows.step.isin(closing.LAST_QUARTER)]
    before = rested_before(rows)
    rested = np.array([key in before for key in zip(rows.game, rows.team, rows.step)])
    first = rows.step.to_numpy() == closing.LAST_QUARTER[0]
    return np.array([[mix[:, 0] for mix in closing.coach_mix(rows[first | (rested == choice)])]
                     for choice in (False, True)])


def weighted_games(learn, rows, policies, price):
    """Score each policy on real results only, with importance sampling.

    A game counts when its coach rested each time that the rule says rest. Its weight is 1 divided by the chance that
    real coaches rest there. A coach who rests tends to go on, so the chance depends on his choice before. The seasons
    of learn give it. The mean weight is close to 1 when these chances are right.
    Return the days, the weights, the wins and the starter minutes of each complete last quarter.
    """
    part = rows[rows.step.isin(closing.LAST_QUARTER)].sort_values(['game', 'team', 'step'])
    part = part[part.groupby(['game', 'team']).step.transform('size') == STEPS]
    shape = (-1, STEPS)
    step = part.step.to_numpy(int)-closing.LAST_QUARTER[0]
    lead = np.clip(part.lead.to_numpy(int)-closing.MARGINS[0], 0, LEADS-1)
    rested = part.ours.to_numpy() == 0
    before = np.where(step > 0, np.roll(rested, 1), False).astype(int)
    chance = rest_chances(learn)[before, step, lead]
    minutes = closing.STEP_MINUTES*part.ours.to_numpy().reshape(shape).sum(axis=1)
    after = part.after.to_numpy().reshape(shape)[:, -1]
    wins = np.where(after > 0, 1.0, np.where(after == 0, 0.5, 0.0))
    weights = {}
    for name, rest in policies.items():
        asked = rest[step, lead]
        ratio = np.where(asked, np.where(rested, 1/np.maximum(chance, 1e-9), 0.0), 1.0)
        weights[name] = ratio.reshape(shape).prod(axis=1)
    return part.day.to_numpy().reshape(shape)[:, 0], weights, wins, minutes


def importance_scores(learn, rows, policies, price, rng):
    days, weights, wins, minutes = weighted_games(learn, rows, policies, price)
    outcome = 100*(wins-price*minutes)
    codes = np.unique(days, return_inverse=True)[1]
    count, result = codes.max()+1, {}
    draws = [np.bincount(rng.integers(0, count, count), minlength=count) for _ in range(BOOTSTRAP)]
    coach = np.bincount(codes, outcome, count), np.bincount(codes, minlength=count)
    for name, weight in weights.items():
        total, size = np.bincount(codes, weight*outcome, count), np.bincount(codes, weight, count)
        gains = [d @ total/(d @ size)-d @ coach[0]/(d @ coach[1]) for d in draws]
        result[name] = {'value_points': float(weight @ outcome/weight.sum()),
                        'gain_on_coach': interval(weight @ outcome/weight.sum()-outcome.mean(), gains),
                        'team_games': len(weight), 'games_that_follow_the_rule': int((weight > 0).sum()),
                        'mean_weight': float(weight.mean()),
                        'effective_team_games': float(weight.sum()**2/(weight**2).sum())}
    return result


def interval(value, draws):
    low, high = np.percentile(draws, [2.5, 97.5])
    return {'value': float(value), 'low': float(low), 'high': float(high)}


def differences(learn, rows, policies, pairs, price, rng):
    """Return each difference between 2 policies, with a 95% interval: draw days of the season and learn them again."""
    def measure(part):
        table = scores(season_model(learn, part), part, policies, price)
        return [[table[a][key]-table[b][key] for key in ('value_points', 'win_chance', 'starter_minutes')]
                for a, b in pairs]

    last = rows[rows.step.isin(closing.LAST_QUARTER)].reset_index(drop=True)
    days = list(last.groupby('day').indices.values())
    draws = np.array([measure(last.iloc[np.concatenate([days[k] for k in rng.integers(0, len(days), len(days))])])
                      for _ in range(BOOTSTRAP)])
    point = measure(last)
    return {f'{a} minus {b}': {key: interval(scale*point[p][k], scale*draws[:, p, k]) for k, (key, scale) in enumerate(
        (('value_points', 1), ('win_chance_points', 100), ('starter_minutes', 1)))} for p, (a, b) in enumerate(pairs)}


def simulated_log(model, rows, rng):
    """Return rows with the same first leads and the usual choices of coaches, but moves from the model.

    The log has the same size as the real one, but nothing hidden drives the choice of the coach.
    """
    matrices, coach = closing.kernels(model), closing.coach_mix(rows)
    lead, parts = closing.starts(rows), []
    for i, step in enumerate(closing.LAST_QUARTER):
        ours = (np.cumsum(coach[i][lead], axis=1) < rng.random(len(lead))[:, None]).sum(axis=1)
        ours = np.minimum(ours, closing.FIVE)
        chances = np.stack([matrices[i][count] for count in COUNTS])[ours, lead]
        after = np.minimum((np.cumsum(chances, axis=1) < rng.random(len(lead))[:, None]).sum(axis=1), LEADS-1)
        parts.append({'step': np.full(len(lead), step), 'lead': closing.MARGINS[lead], 'ours': ours,
                      'after': closing.MARGINS[after]})
        lead = after
    return type(rows)({key: np.concatenate([part[key] for part in parts]) for key in parts[0]})


# Checks of the formulation.

def markov_check(rows, rng):
    """Measure if the last move of the lead helps to predict the next one, when the state is already known."""
    last = rows[rows.step.isin(closing.LAST_QUARTER)].sort_values(['game', 'team', 'step']).copy()
    last['previous'] = (last.after-last.lead).groupby([last.game, last.team]).shift()
    same = last.step.groupby([last.game, last.team]).diff().eq(1)
    result = []
    for step in list(closing.LAST_QUARTER)[1:]:
        part = last[same & (last.step == step)]
        x = part[['lead', 'strength', 'previous']].to_numpy(float)
        y = (part.after-part.lead).to_numpy(float)
        codes = np.unique(part.day, return_inverse=True)[1]
        count = codes.max()+1
        xx, xy = np.zeros((count, 3, 3)), np.zeros((count, 3))
        np.add.at(xx, codes, x[:, :, None]*x[:, None, :])
        np.add.at(xy, codes, x*y[:, None])
        draws = []
        for _ in range(BOOTSTRAP):
            k = rng.integers(0, count, count)
            draws.append(np.linalg.solve(xx[k].sum(axis=0), xy[k].sum(axis=0))[2])
        beta = np.linalg.solve(xx.sum(axis=0), xy.sum(axis=0))
        noise, size = y-x @ beta, part.lead.abs().to_numpy()
        result.append({'minutes_left': 2*(closing.STEPS-step), 'previous_move': interval(beta[2], draws),
                       'spread': {name: float(noise[chosen].std()) for name, chosen in (
                           ('lead 0 to 5', size <= 5), ('6 to 15', (size > 5) & (size <= 15)), ('more', size > 15))}})
    return result


def confounding(rows, rng):
    """Compare the value of a starter in the first and in the last quarter, and show who rests at the same time."""
    last = rows[rows.step.isin(closing.LAST_QUARTER)]
    days, draws = list(last.reset_index(drop=True).groupby('day').indices.values()), []
    for _ in range(BOOTSTRAP):
        k = rng.integers(0, len(days), len(days))
        draws.append(closing.slope(last.iloc[np.concatenate([days[j] for j in k])]))
    decided = last[last.lead.abs() >= 15]
    ours, theirs, before = decided.ours == 0, decided.theirs == 0, rested_before(rows)
    again = np.array([key in before for key in zip(decided.game, decided.team, decided.step)])
    return {'starter_points_first_quarter': float(closing.slope(rows[rows.step.isin(closing.FIRST_QUARTER)])),
            'starter_points_last_quarter': interval(closing.slope(last), draws),
            'opponent_rests_when_we_rest': float(theirs[ours].mean()),
            'opponent_rests_when_we_play': float(theirs[~ours].mean()),
            'rests_after_rest': float(ours[again].mean()), 'rests_after_play': float(ours[~again].mean())}


def coverage(rows, price, problem, start):
    """Count the real moves of each state and action, and compare them with the visits that a choice needs."""
    counts = move_counts(logged_moves(rows, price, 1), 1)
    best = greedy(solve_exact(problem))
    visits, needed = visit_shares(problem, best, start)/STEPS, needed_visits(problem)
    fewest = counts.min(axis=2)
    order = np.argsort(needed, axis=None)
    middle = np.searchsorted(np.cumsum(visits.ravel()[order]), [0.25, 0.5, 0.75])
    rare = [{'from': low, 'to': high, 'moves': int(part.sum()), 'rest_share': float(part[..., REST].sum()/part.sum())}
            for low, high in ((0, 9), (10, 14), (15, 19), (20, 24), (25, 60))
            for part in [counts[:, (np.abs(closing.MARGINS) >= low) & (np.abs(closing.MARGINS) <= high)]]]
    return {'moves': int(counts.sum()), 'state_actions': int(counts.size),
            'never_seen': int((counts == 0).sum()), 'states_with_30_moves_of_both': int((fewest >= 30).sum()),
            'states': int(fewest.size), 'visits_with_30_moves_of_both': float(visits[fewest >= 30].sum()),
            'visits_with_enough_moves': float(visits[fewest >= needed].sum()),
            'needed_visits_quartiles': [float(needed.ravel()[order[k]]) for k in middle], 'by_lead': rare}


def simulated_part(problem, start):
    """Try each setting of Q-learning, choose 1 and give it more episodes."""
    settings = [(rate, exploration) for rate in RATES for exploration in EXPLORATIONS]
    curves = learning_curves(problem, start, CHECKPOINTS, settings)
    chosen = min(curves, key=lambda row: row['curve'][-1]['value_gap_points']['mean'])
    longer = learning_curves(problem, start, LONG_CHECKPOINTS, [(chosen['rate'], chosen['exploration'])])[0]
    fixed = {'always play': np.zeros((STEPS, LEADS), bool), 'always rest': np.ones((STEPS, LEADS), bool),
             'rest from 20 points': np.tile(np.abs(closing.MARGINS) >= 20, (STEPS, 1))}
    return {'simple_rules': {name: against_exact(problem, rest, start) for name, rest in fixed.items()},
            'settings': curves, 'chosen_with_more_episodes': longer}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--data', type=Path, default=Path('data/processed'))
    arguments = parser.parse_args()
    if arguments.output.exists():
        raise SystemExit(f'{arguments.output} exists. Choose a new folder.')

    rows, rng = closing.read_steps(arguments.data), np.random.default_rng(42)
    dates = read_table(arguments.data, 'games', ['game_id', 'game_date']).set_index('game_id').game_date
    rows['day'] = rows.game.map(dates).astype(str).str[:10]
    price = closing.PRICES[PRICE_NAME]
    learn = rows[rows.season <= closing.LAST_LEARN]
    model = season_model(learn, learn)
    problem = closing_problem(model, price)
    start = np.bincount(closing.starts(learn), minlength=LEADS)/len(closing.starts(learn))
    exact = greedy(solve_exact(problem))
    result = {'price': price, 'states': STEPS*LEADS, 'exact_limits': closing.limits(exact),
              'discounts': {str(gamma): {**against_exact(problem, greedy(solve_exact(problem, gamma)), start),
                                         'limits': closing.limits(greedy(solve_exact(problem, gamma)))}
                            for gamma in DISCOUNTS},
              'markov': markov_check(learn, rng), 'simulated': simulated_part(problem, start)}

    chosen, candidates = choose_offline(rows[rows.season <= closing.CHECK_SEASON], price)
    width, least = chosen['width'], chosen['least_moves']
    policies = {'coach': np.zeros_like(exact), 'exact MDP': exact,
                'offline Q-learning': learn_offline(learn, price, width, least),
                'rest from 20 points': np.tile(np.abs(closing.MARGINS) >= 20, (STEPS, 1))}
    logs = [simulated_log(model, learn, rng) for _ in range(SIMULATED_LOGS)]
    log_size = []
    for row in candidates:
        clean = [against_exact(problem, learn_offline(log, price, row['width'], row['least_moves']), start)
                 for log in logs]
        log_size.append({
            'width': row['width'], 'least_moves': row['least_moves'],
            'real_log': against_exact(problem, learn_offline(learn, price, row['width'], row['least_moves']), start),
            'simulated_logs': {key: {'mean': float(np.mean([score[key] for score in clean])),
                                     'low': min(score[key] for score in clean),
                                     'high': max(score[key] for score in clean)} for key in clean[0]}})
    offline = policies['offline Q-learning']
    result['offline'] = {
        'candidates': candidates, 'chosen': {'width': width, 'least_moves': least},
        'coverage': coverage(learn, price, problem, start), 'confounding': confounding(learn, rng),
        'limits': closing.limits(offline), 'rests': [closing.MARGINS[rest].tolist() for rest in offline],
        'real_and_simulated_logs': log_size}
    test = rows[rows.season == closing.TEST_SEASON]
    pairs = [('offline Q-learning', 'exact MDP'), ('offline Q-learning', 'coach'), ('exact MDP', 'coach')]
    result['test 2025-26'] = {
        'policies': scores(season_model(learn, test), test, policies, price),
        'differences': differences(learn, test, policies, pairs, price, rng),
        'real_games': {name: closing.real_games_check(test, policies[name]) for name in list(policies)[1:]},
        'importance_sampling': importance_scores(learn, test, policies, price, rng)}
    arguments.output.mkdir(parents=True)
    (arguments.output/'metrics.json').write_text(json.dumps(result, indent=1)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=1))


if __name__ == '__main__':
    main()
