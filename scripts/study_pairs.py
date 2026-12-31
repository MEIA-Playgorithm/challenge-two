"""Do some team mates play better together than apart? Which ones does the coach keep together?

Run from the repository root. Each part writes 1 file in the folder and never replaces it:
  python scripts/study_pairs.py rules reports/pairs_new
  python scripts/study_pairs.py effects reports/pairs_new
  python scripts/study_pairs.py power reports/pairs_new
  python scripts/study_pairs.py test reports/pairs_new
rules mines association rules (who is on court together) in the first half of each season and checks them in the second
half. effects measures the value of the pairs in points. Both use the seasons 2019-20 to 2024-25. power hides pair
values of a known size in the real schedule and counts how often effects finds them. test runs 2025-26 once, with the
settings that effects chose. Each part takes 1 to 3 minutes. See docs/PAIRS.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from itertools import combinations, permutations
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from scipy import sparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pair_effects import GAME_SECONDS, Likelihood, design, fit, likelihood  # noqa: E402
from pair_rules import apriori, chance_together, rules  # noqa: E402
from pair_stints import FIVE, QUARTERS, read_stints  # noqa: E402
from study_game_data import ASSIST, REBOUND, read_table  # noqa: E402

LAST_CHOICE, TEST = 2024, 2025
SEED, DRAWS = 42, 2000

# Rules: a rule needs 10% of the minutes of the team and is right in 60% of them. A pair needs 10 games together in each
# half, and each player needs 20% of the minutes.
SUPPORT, CONFIDENCE, LIFTS = 0.10, 0.60, (1.05, 1.10, 1.20)
HALF, SHARED_GAMES, PLAYED = 41, 10, 0.20

# Effects: the seasons before the current one that also teach the model, and the weights of the shrinkage.
SCORED = range(2020, LAST_CHOICE+1)
WINDOWS = (0, 1, 2)
PLAYER_PENALTIES = (20, 40, 80, 160)
PAIR_PENALTIES = (100, 200, 400, 1000, 4000)
SPREAD_PENALTIES = (50, 100, 200, 400, 700, 1000, 1500, 2500, 4000, 10000, 100000)
KIND_PENALTY = 10
SHUFFLES = 200
# Power: the spread of the hidden pair values, in points for 48 minutes together.
HIDDEN = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0)
REPEATS = 100
# The limit of a likelihood ratio with a 95% interval, and with a 5% chance of a false find at the edge 0.
INTERVAL, FOUND = 3.84, 2.71


def interval(rows, groups, statistic):
    """Return the statistic of the column sums of rows and its 95% interval, from random draws of the groups."""
    codes = pd.factorize(pd.Series(list(groups)))[0]
    sums = np.zeros((codes.max()+1, rows.shape[1]))
    np.add.at(sums, codes, rows)
    rng = np.random.default_rng(SEED)
    draws = [statistic(sums[rng.integers(len(sums), size=len(sums))].sum(axis=0)) for _ in range(DRAWS)]
    return [float(statistic(sums.sum(axis=0))), *np.quantile(draws, (0.025, 0.975)).tolist()]


# Part 1: the rules


def team_minutes(stints):
    """Return {(season, team): [(game, lineups)]} in the order of the games, with the lineup in the middle of each minute."""
    result = {}
    for game, rows in stints.sort_values(['day', 'game', 'period', 'start'], ascending=[True, True, True, False],
                                         kind='stable').groupby('game', sort=False):
        first = rows.iloc[0]
        for side, team in (('ours', first.home), ('theirs', first.away)):
            lineups = [lineup for start, seconds, lineup in zip(rows.start, rows.seconds, rows[side])
                       for _ in range(marks(start, start-seconds))]
            result.setdefault((first.season, team), []).append((game, lineups))
    return result


def marks(start, end):
    """Return how many middles of a minute lie in this part of a quarter. start and end are seconds left."""
    return int(np.floor((start-30)/60)-np.floor((end-30)/60))


def meetings(games):
    """Count, for each 2 players of a team in the games where both play: games, minutes, minutes of each one, minutes
    together and the minutes together by chance."""
    pairs = {}
    for _, lineups in games:
        names = sorted({player for lineup in lineups for player in lineup})
        court = np.array([[player in lineup for player in names] for lineup in lineups], dtype=float)
        together = court.T @ court
        chance = chance_together(court.mean(axis=0))*len(lineups)
        for a, b in combinations(range(len(names)), 2):
            total = pairs.setdefault((names[a], names[b]), np.zeros(6))
            total += (1, len(lineups), together[a, a], together[b, b], together[a, b], chance[a, b])
    return pairs


def usual(pair):
    """A pair counts when both players really play."""
    games, minutes, first, second, _, _ = pair
    return games >= SHARED_GAMES and min(first, second) >= PLAYED*minutes


def sure(pair, swap, sits, joint):
    """Return how often the second player is on court when the first one is on court, or sits."""
    _, minutes, first, second, *shared = pair
    if swap:
        first, second = second, first
    if sits:
        return (second-shared[joint])/max(minutes-first, 1e-9)
    return shared[joint]/first


def baskets(games):
    """Return the items and the table of the baskets of a team."""
    names = sorted({player for _, lineups in games for lineup in lineups for player in lineup})
    place = {player: number for number, player in enumerate(names)}
    table = []
    for _, lineups in games:
        there = {player for lineup in lineups for player in lineup}
        for lineup in lineups:
            row = np.zeros(2*len(names), dtype=bool)
            row[[place[player] for player in lineup]] = True
            row[[len(names)+place[player] for player in there-lineup]] = True
            table.append(row)
    return [('on', name) for name in names]+[('sits', name) for name in names], np.array(table)


def mine(games):
    items, table = baskets(games)
    support = apriori(table, SUPPORT)
    return items, table, support, rules(support, CONFIDENCE)


def later_confidence(items, table, rule_items, then):
    """Return how often the rule is right in other baskets, or None when it applies less than 100 times."""
    place = {item: number for number, item in enumerate(items)}
    if any(item not in place for item in (*rule_items, then)):
        return None
    rows = table[:, [place[item] for item in rule_items]].all(axis=1)
    return float(table[rows, place[then]].mean()) if rows.sum() >= 100 else None


def study_rules(stints):
    teams = team_minutes(stints)
    counts, triples, forecasts, found, pairs = Counter(), [], [], [], []
    for (season, team), games in teams.items():
        if len(games) < HALF+20:
            continue
        halves = games[:HALF], games[HALF:]
        items, _, support, team_rules = mine(halves[0])
        later_items, later_table = baskets(halves[1])
        early, late = (meetings(part) for part in halves)
        counts['team seasons'] += 1
        counts['frequent sets'] += len(support)
        counts['rules'] += len(team_rules)
        best = {(rest, then): share for rest, then, _, share, _ in team_rules}
        for (rest, then), share in best.items():
            if len(rest) == 2:
                # The best rule with 1 of the 2 conditions. A rule below the confidence limit counts as the limit.
                shorter = max(((best.get(((item,), then), 0), item) for item in rest))
                counts['rules with 2 conditions'] += 1
                if shorter[0] and share-shorter[0] >= 0.1:
                    now = [later_confidence(later_items, later_table, [items[item] for item in some], items[then])
                           for some in (rest, (shorter[1],))]
                    if None not in now:
                        triples.append((share-shorter[0], now[0]-now[1]))
        for key, pair in early.items():
            if not usual(pair) or key not in late or not usual(late[key]):
                continue
            after = late[key]
            pairs.append((season, team, *key, pair[4]/pair[5], after[4]/after[5], pair[4]/pair[1], pair[5]/pair[1]))
            for swap in (False, True):
                for sits in (False, True):
                    now = sure(pair, swap, sits, 0)
                    base = pair[2 if swap else 3]/pair[1]
                    chance = sure(pair, swap, sits, 1)
                    truth = sure(after, swap, sits, 0)
                    if sits:
                        forecasts.append((season, team, truth, base, chance, now))
                    minutes = (pair[1]-pair[3 if swap else 2]) if sits else pair[3 if swap else 2]
                    for later, then_on in ((truth, True), (1-truth, False)):
                        confidence = now if then_on else 1-now
                        if confidence < CONFIDENCE or minutes*confidence < SUPPORT*pair[1]:
                            continue
                        by_chance = chance if then_on else 1-chance
                        after_chance = sure(after, swap, sits, 1)
                        after_chance = after_chance if then_on else 1-after_chance
                        found.append(('sits' if sits else 'on', 'on' if then_on else 'sits', season, team, confidence,
                                      confidence/(base if then_on else 1-base), confidence/by_chance, later,
                                      later/after_chance))
    pairs = pd.DataFrame(pairs, columns=['season', 'team', 'a', 'b', 'early', 'late', 'share', 'chance'])
    found = pd.DataFrame(found, columns=['if', 'then', 'season', 'team', 'confidence', 'lift', 'chance_lift', 'later',
                                         'later_chance_lift'])
    forecasts = np.array([row[2:] for row in forecasts]), [row[:2] for row in forecasts]
    return {
        'counts': dict(counts),
        'rules_of_2_players': [rule_summary(found[found.chance_lift >= lift], lift) for lift in (0.0, *LIFTS)],
        'kinds': {f'{a} then {b}': rule_summary(part[part.chance_lift >= LIFTS[1]], LIFTS[1])
                  for (a, b), part in found.groupby(['if', 'then'])},
        'pairs': pair_summary(pairs),
        'second_condition': {
            'rules_10_points_surer': len(triples),
            'gain_first_half': float(np.mean([row[0] for row in triples])) if triples else None,
            'gain_second_half': float(np.mean([row[1] for row in triples])) if triples else None},
        'forecast_when_he_sits': forecast_summary(*forecasts)}, pairs


def rule_summary(found, lift):
    if not len(found):
        return {'lift_from': lift, 'rules': 0}
    groups = list(zip(found.season, found.team))
    ones = np.ones(len(found))
    return {'lift_from': lift, 'rules': len(found), 'confidence': float(found.confidence.mean()),
            'lift_against_chance': float(found.chance_lift.mean()),
            'later_confidence': interval(np.column_stack([found.later, ones]), groups, lambda s: s[0]/s[1]),
            'later_lift_against_chance': interval(np.column_stack([found.later_chance_lift, ones]), groups,
                                                  lambda s: s[0]/s[1]),
            'later_above_chance': interval(np.column_stack([found.later_chance_lift > 1, ones]), groups,
                                           lambda s: s[0]/s[1]),
            'later_still_from_lift': float((found.later_chance_lift >= lift).mean()),
            'later_confidence_from_60': float((found.later >= CONFIDENCE).mean())}


def pair_summary(pairs):
    groups = list(zip(pairs.season, pairs.team))
    x, y = np.log(pairs.early.clip(lower=0.05)), np.log(pairs.late.clip(lower=0.05))
    result = {'pairs': len(pairs), 'correlation_of_the_halves': interval(
        np.column_stack([np.ones(len(x)), x, y, x*x, y*y, x*y]), groups,
        lambda s: (s[5]/s[0]-s[1]*s[2]/s[0]**2)/np.sqrt((s[3]/s[0]-(s[1]/s[0])**2)*(s[4]/s[0]-(s[2]/s[0])**2)))}
    for name, chosen, right in (('together', pairs.early >= 1.2, pairs.late > 1), ('apart', pairs.early <= 0.8, pairs.late < 1)):
        part = pairs[chosen]
        result[name] = {
            'pairs': len(part), 'early': float(part.early.mean()), 'late': float(part.late.mean()),
            'same_side_later': interval(np.column_stack([right[chosen], np.ones(len(part))]),
                                        list(zip(part.season, part.team)), lambda s: s[0]/s[1]),
            'same_side_of_all_pairs': float(right.mean())}
    return result


def forecast_summary(values, groups):
    """Return the mean error, in points of percent, of 3 forecasts of how often B is on court while A sits."""
    truth, errors = values[:, 0], 100*np.abs(values[:, 1:]-values[:, :1])
    ones = np.ones(len(truth))
    names = ('usual minutes of B', 'chance', 'rule')
    result = {'cases': len(truth), 'error': {name: float(errors[:, i].mean()) for i, name in enumerate(names)}}
    for i, name in enumerate(names[:2]):
        result[f'rule better than {name}'] = interval(np.column_stack([errors[:, i]-errors[:, 2], ones]), groups,
                                                      lambda s: s[0]/s[1])
    return result


# Part 2: the value of the pairs


def halves(stints, season):
    """Return the stints of the first half of a season and of the second half. The day of the middle game splits them."""
    rows = stints[stints.season == season]
    days = rows.drop_duplicates('game').day.sort_values()
    middle = days.iloc[len(days)//2]
    return rows[rows.day < middle], rows[rows.day >= middle]


def positions(folder):
    """Return the kind of each player: big (center), wing (forward) or guard."""
    table = read_table(folder, 'players', ['player_id', 'guard', 'forward', 'center'])
    return {row.player_id: 'big' if row.center == 1 else 'wing' if row.forward == 1 else 'guard'
            for row in table.itertuples()}


def kinds_table(stints, kinds):
    """Return, for each stint, the pairs of each 2 kinds of the home team minus those of the away team."""
    names = {pair: number for number, pair in enumerate(
        [('big', 'big'), ('big', 'guard'), ('big', 'wing'), ('guard', 'guard'), ('guard', 'wing'), ('wing', 'wing')])}
    known = {}

    def count(lineup):
        if lineup not in known:
            row = np.zeros(len(names))
            for a, b in combinations([kinds.get(player, 'wing') for player in lineup], 2):
                row[names[tuple(sorted((a, b)))]] += 1
            known[lineup] = row
        return known[lineup]
    return sparse.csr_matrix(np.array([count(ours)-count(theirs) for ours, theirs in zip(stints.ours, stints.theirs)]))


def prepare(stints, season, window):
    """Return the stints that teach the model (the earlier seasons of the window and the first half of the season), the
    stints of the second half, and the tables of both."""
    first, second = halves(stints, season)
    train = pd.concat([stints[stints.season.between(season-window, season-1)], first])
    learned = design(train)
    return train, second, learned, design(second, learned[4])


def scored_rows(prepared, player, pairs=(), kinds=None):
    """Return 1 row for each stint of the second half: weight, points, forecast of the players, and for each pair penalty
    the forecast with the players learned next to the pairs and its pair part."""
    train, second, (single, double, target, weights, _), later = prepared
    alone, _ = fit(single, double, target, weights, player)
    rows = {'day': second.day.to_numpy(), 'weight': later[3], 'points': later[2], 'players': later[0] @ alone,
            'pairs': {}, 'shuffled': {}}
    for pair in pairs:
        values, parts = fit(single, double, target, weights, player, pair)
        rows['pairs'][pair] = later[0] @ values, later[1] @ parts
        rows['shuffled'][pair] = shuffled(double, later[1], weights, parts)
    if kinds:
        values, parts = fit(single, kinds_table(train, kinds), target, weights, player, KIND_PENALTY)
        rows['kinds'] = later[0] @ values, kinds_table(second, kinds) @ parts
    return rows


def shuffled(double, later, weights, parts):
    """Return the pair part of the forecast with the pair values in a random order, among pairs with similar minutes."""
    minutes = np.asarray(abs(double).T @ weights).ravel()
    groups = np.array_split(np.argsort(minutes), 20)
    rng = np.random.default_rng(SEED)
    mixed = np.zeros((len(parts), SHUFFLES))
    for column in range(SHUFFLES):
        for group in groups:
            mixed[group, column] = parts[rng.permutation(group)]
    return later @ mixed


def gain(rows, forecast, part):
    """Compare a forecast with pairs with the forecast of the players alone. The gain is in % of the variance.

    slope is 1 when the pair part is exactly right and 0 when it says nothing.
    """
    def together(pick):
        return np.concatenate([pick(row) for row in rows])
    weight, points, players = (together(lambda row, name=name: row[name]) for name in ('weight', 'points', 'players'))
    whole = together(lambda row: forecast(row)[0]+forecast(row)[1])
    pair = together(lambda row: part(row))
    left = points-together(lambda row: forecast(row)[0])
    sums = np.column_stack([weight*points**2, weight*(points-players)**2, weight*(points-whole)**2, weight*pair*left,
                            weight*pair**2])
    days = together(lambda row: row['day'])
    return {'variance_explained': interval(sums, days, lambda s: 100*(1-s[2]/s[0])),
            'gain_over_players': interval(sums, days, lambda s: 100*(s[1]-s[2])/s[0]),
            'slope_of_the_pair_part': interval(sums, days, lambda s: s[3]/s[4])}


def players_score(rows):
    weight, points, players = (np.concatenate([row[name] for row in rows]) for name in ('weight', 'points', 'players'))
    sums = np.column_stack([weight*points**2, weight*(points-players)**2, weight*players*points, weight*players**2])
    days = np.concatenate([row['day'] for row in rows])
    return {'variance_explained': interval(sums, days, lambda s: 100*(1-s[1]/s[0])),
            'slope': interval(sums, days, lambda s: s[2]/s[3])}


def shuffle_test(rows, pair):
    """Return the slope of the real pair values and the share of the shuffled values with a slope at least as high."""
    top, bottom, real = np.zeros(SHUFFLES), np.zeros(SHUFFLES), np.zeros(2)
    for row in rows:
        values, part = row['pairs'][pair]
        left = row['weight']*(row['points']-values)
        mixed = row['shuffled'][pair]
        top += left @ mixed
        bottom += row['weight'] @ mixed**2
        real += left @ part, row['weight'] @ part**2
    slopes = top/bottom
    return {'real_slope': float(real[0]/real[1]), 'shuffled_mean': float(slopes.mean()),
            'shuffled_95': np.quantile(slopes, (0.025, 0.975)).tolist(),
            'share_as_high': float((1+(slopes >= real[0]/real[1]).sum())/(1+SHUFFLES))}


def profile(curves, noise):
    """Return the best spread of the pair values and its 95% limits from the sum of the seasons.

    curves holds minus 2 log likelihood for each penalty, minus the one without pairs.
    """
    total = np.sum(curves, axis=0)
    best = min(0.0, float(total.min()))
    spreads = noise/np.sqrt(np.array(SPREAD_PENALTIES))
    inside = [spread for spread, value in zip(spreads, total) if value-best <= INTERVAL]
    # Between 2 penalties of the grid, a straight line gives the upper limit.
    order = np.argsort(spreads)
    grid, height = np.r_[0.0, spreads[order]], np.r_[0.0, total[order]]-best
    start = int(np.argmin(height))
    upper = next((float(np.interp(INTERVAL, height[i:i+2], grid[i:i+2])) for i in range(start, len(grid)-1)
                  if height[i] <= INTERVAL < height[i+1]), float(grid[-1]))
    lower = 0.0 if height[0] <= INTERVAL else float(min(inside))
    return {'best_spread': 0.0 if best == 0 else float(spreads[int(total.argmin())]), 'lower': lower, 'upper': upper,
            'likelihood_ratio': -best, 'curve': dict(zip(map(str, SPREAD_PENALTIES), total.tolist()))}


def spread_of_pairs(stints, seasons):
    """Estimate how large the pair values are, with all the stints of each season, and no choice of a penalty."""
    models = {season: Likelihood(*design(stints[stints.season == season])[:4]) for season in seasons}
    alone = {player: {season: model.score(player) for season, model in models.items()} for player in PLAYER_PENALTIES}
    player = min(alone, key=lambda name: sum(score for score, _ in alone[name].values()))
    curves = {season: [model.score(player, pair)[0]-alone[player][season][0] for pair in SPREAD_PENALTIES]
              for season, model in models.items()}
    noise = float(np.mean([noise for _, noise in alone[player].values()]))
    return {'player_penalty': player, 'noise': noise, 'player_spread': noise/float(np.sqrt(player)),
            'pairs': {season: model.double.shape[1] for season, model in models.items()},
            'together': profile(list(curves.values()), noise),
            'by_season': {season: profile([curve], noise) for season, curve in curves.items()}}


def points_for_production(folder, first, last):
    """Return the points of margin for 1 more unit of production than the opponent, from the same games."""
    games = read_table(folder, 'games', ['game_id', 'season_start', 'home_team_id', 'home_score', 'away_score'])
    games = games[games.season_start.between(first, last)].drop_duplicates('game_id').set_index('game_id')
    players = read_table(folder, 'player_games', ['game_id', 'team_id', 'points', 'rebounds_total', 'assists'])
    players = players[players.game_id.isin(games.index)]
    made = players.points+REBOUND*players.rebounds_total+ASSIST*players.assists
    side = np.where(players.team_id == players.game_id.map(games.home_team_id), 1, -1)
    lead = (made*side).groupby(players.game_id).sum()
    margin = (games.home_score-games.away_score).reindex(lead.index)
    return float(np.polyfit(lead, margin, 1)[0])


def study_effects(stints, folder):
    kinds = positions(folder)
    tried = []
    for window in WINDOWS:
        prepared = [prepare(stints, season, window) for season in SCORED]
        for player in PLAYER_PENALTIES:
            rows = [scored_rows(one, player) for one in prepared]
            print(window, player, flush=True)
            tried.append({'window': window, 'player_penalty': player, **players_score(rows)})
    best = max(tried, key=lambda row: row['variance_explained'][0])
    rows = [scored_rows(prepare(stints, season, best['window']), best['player_penalty'], PAIR_PENALTIES, kinds)
            for season in SCORED]
    pairs = {pair: {**gain(rows, lambda row, pair=pair: row['pairs'][pair], lambda row, pair=pair: row['pairs'][pair][1]),
                    'shuffled': shuffle_test(rows, pair)} for pair in PAIR_PENALTIES}
    chosen = max(pairs, key=lambda pair: pairs[pair]['gain_over_players'][0])
    size = spread_of_pairs(stints, range(2019, LAST_CHOICE+1))
    price = points_for_production(folder, 2019, LAST_CHOICE)
    return {'candidates_tried': len(tried)+len(pairs)+1, 'players_alone': tried,
            'chosen': {'window': best['window'], 'player_penalty': best['player_penalty'], 'pair_penalty': chosen},
            'pairs': pairs, 'kinds_of_players': gain(rows, lambda row: row['kinds'], lambda row: row['kinds'][1]),
            'by_season': {season: gain([row], lambda one: one['pairs'][chosen], lambda one: one['pairs'][chosen][1])
                          for season, row in zip(SCORED, rows)},
            'size_of_the_pair_values': size, 'points_for_1_production': price,
            'upper_spread_in_production_for_a_shared_minute': size['together']['upper']/48/price}


# Part 3: the power of the measure


def study_power(stints, effects):
    """Hide pair values of a known spread in the real lineups. Return how often the likelihood finds them."""
    size = effects['size_of_the_pair_values']
    player, noise = size['player_penalty'], size['noise']
    rng = np.random.default_rng(SEED)
    ratios = {spread: np.zeros((len(SPREAD_PENALTIES), REPEATS)) for spread in HIDDEN}
    for season in range(2019, LAST_CHOICE+1):
        single, double, target, weights, _ = design(stints[stints.season == season])
        model = Likelihood(single, double, target, weights)
        x = sparse.hstack([single, double]).tocsr()
        worlds = {}
        for spread in HIDDEN:
            players = rng.normal(0, size['player_spread'], (single.shape[1], REPEATS))
            values = np.vstack([players, rng.normal(0, 1, (double.shape[1], REPEATS))*spread])
            points = x @ values+rng.normal(0, 1, (len(target), REPEATS))*noise/np.sqrt(weights)[:, None]
            worlds[spread] = x.T @ (weights[:, None]*points), (weights[:, None]*points**2).sum(axis=0)
        alone = model.factor(player)
        base = {spread: likelihood(*alone, right, total, len(target))[0] for spread, (right, total) in worlds.items()}
        for number, pair in enumerate(SPREAD_PENALTIES):
            factor = model.factor(player, pair)
            for spread, (right, total) in worlds.items():
                ratios[spread][number] += likelihood(*factor, right, total, len(target))[0]-base[spread]
    return {'repeats': REPEATS, 'found_from_ratio': FOUND, 'spreads': [
        {'hidden_spread': spread, 'found': float((np.maximum(0, -table.min(axis=0)) >= FOUND).mean()),
         'median_estimate': float(np.median([profile([column], noise)['best_spread'] for column in table.T]))}
        for spread, table in ratios.items()]}


def study_test(stints, effects):
    """Score 2025-26 once, with the settings of effects."""
    chosen = effects['chosen']
    pair = chosen['pair_penalty']
    rows = [scored_rows(prepare(stints, TEST, chosen['window']), chosen['player_penalty'], (pair,))]
    rules_found, pairs = study_rules(stints[stints.season == TEST])
    return {'chosen': chosen, 'players_alone': players_score(rows),
            'pairs': gain(rows, lambda row: row['pairs'][pair], lambda row: row['pairs'][pair][1]),
            'shuffled': shuffle_test(rows, pair), 'size_of_the_pair_values': spread_of_pairs(stints, [TEST]),
            'rules': rules_found}, pairs


def names_of(folder, pairs):
    """Add the names of the players and write the pairs that a coach keeps together or apart the most."""
    table = read_table(folder, 'players', ['player_id', 'first_name', 'last_name']).drop_duplicates('player_id')
    names = (table.first_name.fillna('')+' '+table.last_name.fillna('')).str.strip()
    names.index = table.player_id
    return pairs.assign(a_name=pairs.a.map(names), b_name=pairs.b.map(names)).round(4)


FILES = ('rules', 'effects', 'power', 'test')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('part', choices=FILES)
    parser.add_argument('output', type=Path)
    parser.add_argument('--data', type=Path, default=Path('data/processed'))
    args = parser.parse_args()
    path = args.output/f'{args.part}.json'
    if path.exists():
        parser.error(f'{path} exists. Choose a new folder.')
    before = {'power': 'effects', 'test': 'effects'}.get(args.part)
    needs = json.loads((args.output/f'{before}.json').read_text()) if before else None
    started = perf_counter()
    first = TEST-max(WINDOWS) if args.part == 'test' else 2019
    stints, quarters = read_stints(args.data, first, LAST_CHOICE if first == 2019 else TEST)
    pairs = None
    if args.part == 'rules':
        result, pairs = study_rules(stints)
    elif args.part == 'effects':
        result = study_effects(stints, args.data)
    elif args.part == 'power':
        result = study_power(stints, needs)
    else:
        result, pairs = study_test(stints, needs)
    result = {'data': {**quarters, 'stints': len(stints), 'games': int(stints.game.nunique())}, **result}
    args.output.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=1)+'\n')
    if pairs is not None:
        names_of(args.data, pairs).to_csv(args.output/f'pairs_{args.part}.csv', index=False)
    print(json.dumps(result, indent=1))
    print(f'{perf_counter()-started:.0f} seconds')


if __name__ == '__main__':
    main()
