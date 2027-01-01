"""Find when the starters can rest in the last quarter, and compare the rule with real coaches.

Run from the repository root: python scripts/study_closing.py reports/closing_new
It rebuilds the score and the players on court every 2 minutes from data/processed/. The model learns from the seasons
2019-20 to 2023-24, without 2021-22. The season 2024-25 checks it, and 2025-26 gives the final score. The run takes about 1 minute.
closing_model.json and closing_games.json in the new folder hold the numbers that the app uses: copy them to
backend/evidence/.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from study_game_data import read_table  # noqa: E402

FIRST_SEASON, LAST_LEARN, CHECK_SEASON, TEST_SEASON = 2019, 2023, 2024, 2025
STEP_MINUTES, QUARTERS, FIVE = 2, 4, 5
QUARTER_STEPS = 12//STEP_MINUTES
STEPS = QUARTERS*QUARTER_STEPS
LAST_QUARTER = range(STEPS-QUARTER_STEPS, STEPS)
FIRST_QUARTER = range(QUARTER_STEPS)
# The middle of each step, in seconds left in the quarter.
MARKS = [720-60*STEP_MINUTES*(i+0.5) for i in range(QUARTER_STEPS)]
MARGINS = np.arange(-60, 61)
CLOSE = 5
# The win chance that the coach gives up for 1 minute of rest of 1 starter.
PRICES = {'careful': 0.0002, 'normal': 0.0005, 'bold': 0.001}
# The simple rules to compare with: rest from this lead or deficit on, at any time of the quarter.
FIXED_LEADS = (12, 15, 18, 20, 22, 25)
NEAR_ROWS = 150
DRAWS = 1000


def lineups(rows):
    """Return the number of starters on court at each mark of a quarter, or None when there are not 5 players.

    rows holds (seconds left, 'in', 'out' or '', player, starter) in order. A player who acts before he comes in started
    the quarter.
    """
    seen, on_court, starter = set(), set(), {}
    for _, move, player, first_five in rows:
        starter[player] = first_five
        if player not in seen and move != 'in':
            on_court.add(player)
        seen.add(player)
    moves, counts = [row for row in rows if row[1]], []
    for mark in MARKS:
        while moves and moves[0][0] >= mark:
            _, move, player, _ = moves.pop(0)
            (on_court.add if move == 'in' else on_court.discard)(player)
        if len(on_court) != FIVE:
            return None
        counts.append(sum(starter[player] for player in on_court))
    return counts


def read_steps(folder):
    """Return 1 row for each team and step: the lead before and after, and the starters of both teams on court."""
    games = read_table(folder, 'games', ['game_id', 'game_date', 'season_start', 'home_team_id', 'away_team_id',
                                         'home_score', 'away_score'])
    games = games[games.season_start.between(FIRST_SEASON, TEST_SEASON)].set_index('game_id')
    players = read_table(folder, 'player_games', ['game_id', 'player_id', 'team_id', 'minutes', 'starting_position'])
    players = players[players.game_id.isin(games.index) & (players.minutes > 0)].copy()
    players['starter'] = players.starting_position.fillna('').str.strip().ne('')
    # The source has no starters for the season 2021-22, so its games take no part.
    known = players.groupby('game_id').starter.sum().eq(2*FIVE)
    games = games[games.index.isin(known.index[known])]
    players = players[players.game_id.isin(games.index)]
    events = read_table(folder, 'play_by_play', ['game_id', 'period', 'clock_seconds_remaining', 'action_type',
                                                 'sub_type', 'player_id', 'order_number', 'score_home', 'score_away'])
    events = events[events.game_id.isin(games.index) & (events.period <= QUARTERS)].copy()

    scores = events[events.score_home.notna() & events.score_away.notna()].copy()
    scores['played'] = scores.period*720-scores.clock_seconds_remaining
    scores['margin'] = scores.score_home-scores.score_away
    scores['total'] = scores.score_home+scores.score_away
    margin = {}
    for step in range(STEPS+1):
        # The events are not in order. The score only grows, so the largest total is the last score.
        before = scores[scores.played <= 60*STEP_MINUTES*step]
        margin[step] = before.loc[before.groupby('game_id').total.idxmax()].set_index('game_id').margin
    margin = pd.DataFrame(margin).fillna({0: 0}).dropna()

    events['player_id'] = events.player_id.astype(str).str.replace('.0', '', regex=False)
    kind, detail = events.action_type.str.lower(), events.sub_type.fillna('').str.lower()
    # A player on the bench can get one of these.
    bench = kind.isin(['ejection', 'violation']) | (kind.eq('foul') & detail.str.contains('tech'))
    events['move'] = detail.where(kind.eq('substitution'), '')
    acts = events[~bench].merge(players[['game_id', 'player_id', 'team_id', 'starter']], on=['game_id', 'player_id'])
    acts = acts.sort_values(['game_id', 'team_id', 'period', 'order_number'])
    court = {}
    for (game, team, period), rows in acts.groupby(['game_id', 'team_id', 'period'], sort=False):
        counts = lineups(list(zip(rows.clock_seconds_remaining, rows.move, rows.player_id, rows.starter)))
        if counts:
            for i, count in enumerate(counts):
                court[(game, team, (period-1)*QUARTER_STEPS+i)] = count

    strength = season_strength(games)
    rows = []
    for game in margin.index:
        info = games.loc[game]
        home, away = info.home_team_id, info.away_team_id
        final = info.home_score-info.away_score
        for step in range(STEPS):
            ours, theirs = court.get((game, home, step)), court.get((game, away, step))
            if ours is None or theirs is None:
                continue
            now, after = margin.at[game, step], margin.at[game, step+1]
            rows.append((game, home, info.season_start, step, now, after, ours, theirs, final > 0, strength[game]))
            rows.append((game, away, info.season_start, step, -now, -after, theirs, ours, final < 0, -strength[game]))
    return pd.DataFrame(rows, columns=['game', 'team', 'season', 'step', 'lead', 'after', 'ours', 'theirs', 'won',
                                       'strength'])


def season_strength(games):
    """Return the mean margin of the home team this season minus the one of the away team, before each game."""
    totals, result = {}, {}
    for game in games.sort_values(['game_date']).itertuples():
        means = []
        for team in (game.home_team_id, game.away_team_id):
            total, count = totals.get((game.season_start, team), (0.0, 0))
            means.append(total/(count+10))
        result[game.Index] = means[0]-means[1]
        margin = game.home_score-game.away_score
        for team, points in ((game.home_team_id, margin), (game.away_team_id, -margin)):
            total, count = totals.get((game.season_start, team), (0.0, 0))
            totals[(game.season_start, team)] = (total+points, count+1)
    return result


def slope(rows):
    """Return the points of 1 more starter than the opponent in 1 step, with the same lead."""
    x = np.column_stack([np.ones(len(rows)), rows.lead, rows.ours-rows.theirs]).astype(float)
    return np.linalg.lstsq(x, (rows.after-rows.lead).to_numpy(float), rcond=None)[0][2]


def starter_effect(rows, rng):
    """Measure the effect in the first quarter, where the usual rotation and not the score chooses the lineup."""
    rows = rows[rows.step.isin(FIRST_QUARTER)]
    x = np.column_stack([np.ones(len(rows)), rows.lead, rows.ours-rows.theirs]).astype(float)
    y = (rows.after-rows.lead).to_numpy(float)
    codes = pd.factorize(rows.game)[0]
    count = codes.max()+1
    xx = np.zeros((count, 3, 3))
    xy = np.zeros((count, 3))
    np.add.at(xx, codes, x[:, :, None]*x[:, None, :])
    np.add.at(xy, codes, x*y[:, None])
    draws = []
    for _ in range(DRAWS):
        chosen = rng.integers(0, count, count)
        draws.append(np.linalg.solve(xx[chosen].sum(axis=0), xy[chosen].sum(axis=0))[2])
    low, high = np.percentile(draws, [2.5, 97.5])
    return {'points': float(slope(rows)), 'low': float(low), 'high': float(high)}


def learn_model(rows, effect):
    """Return how the lead moves in each step of the last quarter, and the usual starters on court in close games."""
    model = {'starter_points': effect, 'steps': []}
    for step in LAST_QUARTER:
        part = rows[rows.step == step]
        change = (part.after-part.lead).to_numpy(float)
        x = np.column_stack([part.lead, part.strength]).astype(float)
        kept, strength = np.linalg.lstsq(x, change, rcond=None)[0]
        noise = np.rint(change-x @ np.array([kept, strength])).astype(int)
        # Both teams of a game are in the rows, so the noise is the same on both sides of 0.
        values, counts = np.unique(np.abs(noise), return_counts=True)
        close = part[part.lead.abs() <= CLOSE]
        model['steps'].append({
            'lead_change': float(kept), 'strength_change': float(strength),
            'usual_starters': float(close.ours.mean()),
            'noise': {int(value): float(count/len(noise)) for value, count in zip(values, counts)}})
    return model


def moves(step, push):
    """Return the chance of each next lead (column) from each lead (row), with the push of the lineup in points."""
    chances = np.zeros((len(MARGINS), len(MARGINS)))
    mean = MARGINS*(1+step['lead_change'])+push
    row = np.arange(len(MARGINS))
    for size, share in step['noise'].items():
        for sign in ((1, -1) if int(size) else (1,)):
            target = np.clip(mean+sign*int(size), MARGINS[0], MARGINS[-1])
            low = np.floor(target).astype(int)
            part = target-low
            chance = share/(2 if int(size) else 1)
            np.add.at(chances, (row, low-MARGINS[0]), chance*(1-part))
            np.add.at(chances, (row, np.minimum(low+1, MARGINS[-1])-MARGINS[0]), chance*part)
    return chances


def kernels(model):
    """Return the moves of the lead for each step and each number of starters on court, from 0 to 5."""
    return [[moves(step, model['starter_points']*(count-step['usual_starters'])) for count in range(FIVE+1)]
            for step in model['steps']]


def usual_mix(model, i):
    """Return the chance of each number of starters when the team plays its usual close-game lineups."""
    usual = model['steps'][i]['usual_starters']
    mix = np.zeros(FIVE+1)
    mix[int(usual)], mix[int(usual)+1] = 1-usual % 1, usual % 1
    return mix


def end_values():
    return np.where(MARGINS > 0, 1.0, np.where(MARGINS == 0, 0.5, 0.0))


def mixed(matrices, values, mix):
    """Return the mean of the next values when mix (margins x starters) says who is on court."""
    return sum(mix[:, count]*(matrices[count] @ values) for count in range(FIVE+1))


def rest_rule(model, matrices, price):
    """Solve the MDP: in each step and lead, rest the starters or play the usual lineups. Return True to rest."""
    values, rule = end_values(), [None]*QUARTER_STEPS
    for i in reversed(range(QUARTER_STEPS)):
        usual = model['steps'][i]['usual_starters']
        play = mixed(matrices[i], values, np.tile(usual_mix(model, i), (len(MARGINS), 1)))-price*STEP_MINUTES*usual
        rest = matrices[i][0] @ values
        rule[i] = rest > play
        values = np.maximum(rest, play)
    return rule


def coach_mix(rows):
    """Return how many starters real coaches use at each lead: the share of each count in the nearest leads."""
    result = []
    for step in LAST_QUARTER:
        part = rows[rows.step == step]
        leads, starters = part.lead.to_numpy(), part.ours.to_numpy(int)
        mix = np.zeros((len(MARGINS), FIVE+1))
        for row, lead in enumerate(MARGINS):
            distance = np.abs(leads-lead)
            near = starters[distance <= max(1, np.partition(distance, NEAR_ROWS)[NEAR_ROWS])]
            mix[row] = np.bincount(near, minlength=FIVE+1)/len(near)
        result.append(mix)
    return result


def score_mix(matrices, mix):
    """Return the exact win chance and the starter minutes of the last quarter from each lead."""
    wins, minutes = end_values(), np.zeros(len(MARGINS))
    for i in reversed(range(QUARTER_STEPS)):
        minutes = STEP_MINUTES*mix[i] @ np.arange(FIVE+1)+mixed(matrices[i], minutes, mix[i])
        wins = mixed(matrices[i], wins, mix[i])
    return wins, minutes


def starts(rows, least=0):
    part = rows[(rows.step == LAST_QUARTER[0]) & (rows.lead.abs() >= least)]
    return np.clip(part.lead.to_numpy(int)-MARGINS[0], 0, len(MARGINS)-1)


def limits(rule):
    """Return for each step the smallest lead, and the smallest deficit, from which the starters always rest."""
    result = []
    for rest in rule:
        ahead = [int(m) for m, r in zip(MARGINS, rest) if m > 0 and rest[MARGINS >= m].all()]
        behind = [int(-m) for m, r in zip(MARGINS, rest) if m < 0 and rest[MARGINS <= m].all()]
        result.append({'ahead': min(ahead, default=None), 'behind': min(behind, default=None)})
    return result


def compare(model, rows, coaches):
    """Return the win chance and the starter minutes of real coaches and of each rule, in all games and decided ones."""
    matrices = kernels(model)
    policies = {'coach': coach_mix(coaches),
                'never rest': [np.tile(usual_mix(model, i), (len(MARGINS), 1)) for i in range(QUARTER_STEPS)]}
    # The real lineups, except where a rule says rest. So the difference with the coach is only the rest.
    rules = {f'coach + {name}': rest_rule(model, matrices, price) for name, price in PRICES.items()}
    rules |= {f'coach + {lead} points': [np.abs(MARGINS) >= lead]*QUARTER_STEPS for lead in FIXED_LEADS}
    policies |= {name: [np.where(rest[:, None], np.eye(FIVE+1)[0], mix) for rest, mix in zip(rule, policies['coach'])]
                 for name, rule in rules.items()}
    result = {}
    for name, mix in policies.items():
        wins, minutes = score_mix(matrices, mix)
        result[name] = {}
        for group, least in (('all games', 0), ('15 points or more', 15)):
            index = starts(rows, least)
            result[name][group] = {'team_games': len(index), 'win_chance': float(wins[index].mean()),
                                   'starter_minutes': float(minutes[index].mean())}
    return result


def real_games_check(rows, rule):
    """Look at the real games: how often a team lost after the first time that the rule said rest while it was ahead,
    how often it won when it was behind, and the starter minutes that its coach still used."""
    part = rows[rows.step.isin(LAST_QUARTER)].sort_values('step')
    result = {side: {'team_games': 0, 'turned': 0, 'starter_minutes_after': 0.0} for side in ('ahead', 'behind')}
    for _, game in part.groupby(['game', 'team'], sort=False):
        if len(game) != QUARTER_STEPS:
            continue
        for i, (lead, won) in enumerate(zip(game.lead, game.won)):
            if rule[i][int(np.clip(lead, MARGINS[0], MARGINS[-1]))-MARGINS[0]] and lead:
                side = result['ahead' if lead > 0 else 'behind']
                side['team_games'] += 1
                side['turned'] += int(won != (lead > 0))
                side['starter_minutes_after'] += STEP_MINUTES*float(game.ours.iloc[i:].sum())
                break
    for side in result.values():
        side['turned_share'] = side['turned']/max(1, side['team_games'])
        side['starter_minutes_after'] /= max(1, side['team_games'])
    return result


def calibration(model, rows):
    """Compare the win chance of the model with the real results, by group of 10 points of win chance."""
    matrices = kernels(model)
    values, pairs = end_values(), []
    coach = coach_mix(rows)
    for i in reversed(range(QUARTER_STEPS)):
        values = mixed(matrices[i], values, coach[i])
        part = rows[rows.step == LAST_QUARTER[i]]
        chance = values[np.clip(part.lead.to_numpy(int)-MARGINS[0], 0, len(MARGINS)-1)]
        pairs.append(np.column_stack([chance, part.won]))
    pairs = np.concatenate(pairs)
    group = np.minimum((pairs[:, 0]*10).astype(int), 9)
    table = [{'from': g/10, 'rows': int((group == g).sum()), 'model': float(pairs[group == g, 0].mean()),
              'real': float(pairs[group == g, 1].mean())} for g in range(10) if (group == g).any()]
    errors = [row['rows']*abs(row['model']-row['real']) for row in table]
    return {'mean_error': float(sum(errors)/len(pairs)), 'groups': table}


def team_games(rows):
    """Return the last quarter of each team in each game: the lead every 2 minutes, and the starters on court."""
    result = {}
    for (game, team), part in rows[rows.step.isin(LAST_QUARTER)].groupby(['game', 'team']):
        part = part.sort_values('step')
        if len(part) == QUARTER_STEPS:
            result.setdefault(str(team), {})[game] = {
                'leads': [int(value) for value in [*part.lead, part.after.iloc[-1]]],
                'starters': [int(value) for value in part.ours], 'won': bool(part.won.iloc[0])}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--data', type=Path, default=Path('data/processed'))
    arguments = parser.parse_args()
    if arguments.output.exists():
        raise SystemExit(f'{arguments.output} exists. Choose a new folder.')

    rows, rng = read_steps(arguments.data), np.random.default_rng(42)
    learn = rows[rows.season <= LAST_LEARN]
    effect = starter_effect(learn, rng)
    model = learn_model(learn, effect['points'])
    matrices = kernels(model)
    rules = {name: rest_rule(model, matrices, price) for name, price in PRICES.items()}
    result = {'games': {int(season): int(part.game.nunique()) for season, part in rows.groupby('season')},
              'starter_effect': effect, 'limits': {name: limits(rule) for name, rule in rules.items()}}
    for season, name in ((CHECK_SEASON, '2024-25'), (TEST_SEASON, '2025-26')):
        part = rows[rows.season == season]
        result[name] = {'calibration': calibration(model, part), 'policies': compare(model, part, part),
                        'real_games': {rule: real_games_check(part, rules[rule]) for rule in PRICES}}
    # What if a starter is worth 2 times more than we measured?
    double = learn_model(learn, 2*effect['points'])
    result['double effect, 2025-26'] = compare(double, rows[rows.season == TEST_SEASON], rows[rows.season == TEST_SEASON])
    result['double effect, limits'] = {name: limits(rest_rule(double, kernels(double), price))
                                       for name, price in PRICES.items()}
    model['coach_starters'] = [[round(float(value), 2) for value in mix @ np.arange(FIVE+1)]
                               for mix in coach_mix(learn)]
    model['prices'] = PRICES
    model['limits'] = {name: limits(rule) for name, rule in rules.items()}
    # What the app shows next to its advice: the real games of the test season, and the minutes against the coach.
    test = result['2025-26']
    coach = test['policies']['coach']['all games']
    model['proof'] = {'season': '2025-26', 'calibration_error': test['calibration']['mean_error'], 'rules': {
        name: {'team_games': sum(side['team_games'] for side in sides.values()),
               'turned': sum(side['turned'] for side in sides.values()),
               'starter_minutes_after': sum(side['starter_minutes_after']*side['team_games'] for side in sides.values())
               / sum(side['team_games'] for side in sides.values()),
               'starter_minutes_saved': coach['starter_minutes']-test['policies'][f'coach + {name}']['all games'][
                   'starter_minutes'],
               'win_chance_lost': coach['win_chance']-test['policies'][f'coach + {name}']['all games']['win_chance']}
        for name, sides in test['real_games'].items()}}
    arguments.output.mkdir(parents=True)
    (arguments.output/'metrics.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    (arguments.output/'closing_model.json').write_text(json.dumps(model)+'\n', encoding='utf-8')
    (arguments.output/'closing_games.json').write_text(
        json.dumps(team_games(rows[rows.season == TEST_SEASON]), separators=(',', ':'))+'\n', encoding='utf-8')
    print(json.dumps(result, indent=1))


if __name__ == '__main__':
    main()
