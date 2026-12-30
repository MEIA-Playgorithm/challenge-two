"""Compare the substitution order of the app with the real lineups, and save the results in a new folder.

Run from the repository root: python scripts/study_substitutions.py reports/substitution_order_new
It rebuilds who was on court from data/processed/ and gives the rules of the app the real minutes of each game. The usual
pattern and the settings come from the seasons 2019-20 to 2023-24. The season 2024-25 checks them. The run takes about 8
minutes.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'backend'/'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai.decision.substitution_states import blocks_after, legal_lineups, runs_after  # noqa: E402
from ai.decision.substitution_timeline import build_timeline  # noqa: E402
from study_game_data import ASSIST, REBOUND, read_table  # noqa: E402

FIRST_SEASON, CHECK_SEASON = 2019, 2024
QUARTERS, QUARTER_BLOCKS, BLOCK_MINUTES, FIVE = 4, 3, 4, 5
BLOCKS = QUARTERS*QUARTER_BLOCKS
LONGEST_RUN = 3
CLOSE_GAME = 5
# The middle of each block, in seconds left in the quarter.
MARKS = (600, 360, 120)
# The rate of a player with few minutes moves to a usual rate of 0.8, with the weight of 50 minutes.
USUAL_RATE, RATE_MINUTES = 0.8, 50
FATIGUE = 0.08
# (substitution cost, order bonus)
SETTINGS = [(0.15, 0.0), (0.5, 0.0), (0.15, 0.1), (0.15, 0.2), (0.5, 0.05), (0.5, 0.1), (0.5, 0.2)]
LEARN_GAMES, CHECK_GAMES = 150, 150
DRAWS = 1000


@dataclass(frozen=True)
class RealGame:
    """A team in a game. The players are in the order of their minutes, and a lineup holds their positions."""

    season: int
    margin: int
    minutes: list[float]
    starters: list[bool]
    rates: list[float]
    lineups: list[frozenset[int]]


def quarter_lineups(events):
    """Return the players of a team in the middle of each block of a quarter, or None when they are not 5.

    events holds (seconds left, 'in', 'out' or '', player) in order. A player who acts before he comes in started the
    quarter.
    """
    seen, on_court = set(), set()
    for _, move, player in events:
        if player not in seen and move != 'in':
            on_court.add(player)
        seen.add(player)
    lineups, moves = [], [event for event in events if event[1]]
    for mark in MARKS:
        while moves and moves[0][0] >= mark:
            _, move, player = moves.pop(0)
            (on_court.add if move == 'in' else on_court.discard)(player)
        if len(on_court) != FIVE:
            return None
        lineups.append(frozenset(on_court))
    return lineups


def real_games(folder):
    games = read_table(folder, 'games', ['game_id', 'season_start', 'home_score', 'away_score'])
    games = games[games.season_start.between(FIRST_SEASON, CHECK_SEASON)].set_index('game_id')
    players = read_table(folder, 'player_games', ['game_id', 'player_id', 'team_id', 'minutes', 'starting_position',
                                                  'points', 'rebounds_total', 'assists'])
    players = players[players.game_id.isin(games.index) & (players.minutes > 0)].copy()
    players['season'] = players.game_id.map(games.season_start)
    players['production'] = players.points+REBOUND*players.rebounds_total+ASSIST*players.assists
    season = players.groupby(['season', 'player_id'])
    players['rate'] = (season['production'].transform('sum')+USUAL_RATE*RATE_MINUTES)/(
        season.minutes.transform('sum')+RATE_MINUTES)
    players['starter'] = players.starting_position.fillna('').str.strip().ne('')

    events = read_table(folder, 'play_by_play', ['game_id', 'period', 'clock_seconds_remaining', 'action_type',
                                                 'sub_type', 'player_id', 'order_number'])
    events = events[events.game_id.isin(games.index) & (events.period <= QUARTERS)].copy()
    events['player_id'] = events.player_id.astype(str).str.replace('.0', '', regex=False)
    kind, detail = events.action_type.str.lower(), events.sub_type.fillna('').str.lower()
    # A player on the bench can get one of these.
    bench = kind.isin(['ejection', 'violation']) | (kind.eq('foul') & detail.str.contains('tech'))
    events['move'] = detail.where(kind.eq('substitution'), '')
    events = events[~bench].merge(players[['game_id', 'player_id', 'team_id']], on=['game_id', 'player_id'])
    events = events.sort_values(['game_id', 'team_id', 'period', 'order_number'])

    quarters, found = {}, 0
    for (game, team, period), rows in events.groupby(['game_id', 'team_id', 'period'], sort=False):
        lineups = quarter_lineups(list(zip(rows.clock_seconds_remaining, rows.move, rows.player_id)))
        if lineups:
            quarters.setdefault((game, team), {})[period] = lineups
            found += 1
    result = []
    for (game, team), rows in players.groupby(['game_id', 'team_id']):
        periods = quarters.get((game, team), {})
        if len(periods) != QUARTERS or rows.starter.sum() != FIVE:
            continue
        rows = rows.sort_values(['minutes', 'player_id'], ascending=False)
        position = {player: index for index, player in enumerate(rows.player_id)}
        lineups = [frozenset(position[player] for player in lineup)
                   for period in range(1, QUARTERS+1) for lineup in periods[period]]
        score = games.loc[game]
        result.append(RealGame(int(score.season_start), int(abs(score.home_score-score.away_score)),
                               rows.minutes.tolist(), rows.starter.tolist(), rows.rate.tolist(), lineups))
    return result, found


def starter_pattern(games):
    """Return the mean number of starters on court in each block of the close games."""
    counts = [[sum(game.starters[i] for i in lineup) for lineup in game.lineups]
              for game in games if game.margin <= CLOSE_GAME]
    return tuple(round(float(value), 2) for value in np.mean(counts, axis=0))


def whole_blocks(minutes):
    """Round the real minutes to blocks that add up to a game. The largest remainders go up."""
    exact = np.array(minutes)/sum(minutes)*BLOCKS*FIVE
    blocks = np.minimum(np.floor(exact), BLOCKS-1)
    for i in np.argsort(-(exact-blocks), kind='stable'):
        if blocks.sum() >= BLOCKS*FIVE:
            break
        blocks[i] += 1
    return [int(value) for value in blocks]


def most_blocks_left(blocks, starters):
    """The simple rule: after the starters, each block takes the players with the most blocks left, and tired ones rest."""
    left, run, order = list(blocks), [0]*len(blocks), []
    for block in range(BLOCKS):
        ranked = sorted(range(len(left)), key=lambda i: (
            left[i] < BLOCKS-block, run[i] >= LONGEST_RUN, -left[i], i))
        chosen = [i for i in ranked if starters[i]] if block == 0 else ranked[:FIVE]
        if min(left[i] for i in chosen) <= 0:
            return None
        run = [run[i]+1 if i in chosen else 0 for i in range(len(left))]
        for i in chosen:
            left[i] -= 1
        order.append(tuple(chosen))
    return order


def best_quarter(budget, opening, usual, values, cost, bonus):
    """Return the best order of a quarter in the MDP of the app, with a balanced game context."""
    @lru_cache(None)
    def best(block, left, runs):
        if block == QUARTER_BLOCKS:
            return 0.0, ()
        options = [opening] if block == 0 and opening else legal_lineups(left, QUARTER_BLOCKS-block, FIVE)
        choices = []
        for lineup in options:
            reward = sum(values[i]*max(0.0, 1-FATIGUE*(runs[i] if runs else 0)) for i in lineup)
            reward += bonus*sum(i in usual[block] for i in lineup)
            reward -= cost*sum(runs[i] == 0 for i in lineup) if runs else 0
            value, rest = best(block+1, blocks_after(left, lineup), runs_after(runs, lineup, len(left)))
            choices.append((reward+value, (lineup, *rest)))
        return max(choices, key=lambda choice: choice[0])
    return best(0, budget, ())[1]


def mdp_order(usual, game, cost, bonus):
    order = []
    for start in range(0, BLOCKS, QUARTER_BLOCKS):
        lineups = usual[start:start+QUARTER_BLOCKS]
        budget = tuple(sum(i in lineup for lineup in lineups) for i in range(len(game.minutes)))
        order.extend(best_quarter(budget, lineups[0] if start == 0 else (), lineups,
                                  [BLOCK_MINUTES*rate for rate in game.rates], cost, bonus))
    return order


def shape(order, game):
    """Return the share of the players in their real blocks, the players who come on, whether all 5 change, the starters
    after half-time and the share of the blocks with no starter."""
    entering = [len(set(after)-set(before)) for before, after in zip(order[:-1], order[1:])]
    right = sum(len(set(lineup) & real) for lineup, real in zip(order, game.lineups))/(BLOCKS*FIVE)
    starters = sum(game.starters[i] for i in order[BLOCKS//2])
    alone = float(np.mean([not any(game.starters[i] for i in lineup) for lineup in order]))
    return right, float(np.mean(entering)), float(np.mean([count == FIVE for count in entering])), starters, alone


def score_game(task):
    """Return the shape of each order: the real one, the 2 rules and, when asked, the MDP with each of SETTINGS."""
    game, pattern, with_mdp = task
    blocks = whole_blocks(game.minutes)
    usual = build_timeline([BLOCK_MINUTES*value for value in blocks], game.starters, BLOCK_MINUTES, FIVE, LONGEST_RUN,
                           pattern)
    simple = most_blocks_left(blocks, game.starters)
    if usual is None or simple is None:
        return None
    orders = {'real': game.lineups, 'most blocks left': simple, 'usual pattern': usual}
    if with_mdp:
        orders |= {f'MDP, cost {cost}, bonus {bonus}': mdp_order(usual, game, cost, bonus) for cost, bonus in SETTINGS}
    return {name: shape(order, game) for name, order in orders.items()}


def summary(rows):
    keys = ('in_real_block', 'players_entering', 'all_5_change', 'starters_after_half_time', 'no_starter')
    return {'games': len(rows), 'orders': {
        name: dict(zip(keys, np.mean([row[name] for row in rows], axis=0).tolist())) for name in rows[0]}}


def gain_interval(rows):
    gains = np.array([row['usual pattern'][0]-row['most blocks left'][0] for row in rows])
    rng = np.random.default_rng(42)
    draws = [gains[rng.integers(0, len(gains), len(gains))].mean() for _ in range(DRAWS)]
    low, high = np.percentile(draws, [2.5, 97.5])
    return {'mean': float(gains.mean()), 'low': float(low), 'high': float(high)}


def sample(games, count):
    return [games[i] for i in np.random.default_rng(42).permutation(len(games))[:count]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--data', type=Path, default=Path('data/processed'))
    arguments = parser.parse_args()
    if arguments.output.exists():
        raise SystemExit(f'{arguments.output} exists. Choose a new folder.')

    games, quarters = real_games(arguments.data)
    learn = [game for game in games if game.season < CHECK_SEASON]
    check = [game for game in games if game.season == CHECK_SEASON]
    pattern = starter_pattern(learn)
    result = {'team_quarters': quarters, 'team_games': {'learn': len(learn), 'check': len(check)}, 'pattern': pattern}
    with Pool() as pool:
        rows = [row for row in pool.map(score_game, [(game, pattern, False) for game in check], chunksize=20) if row]
        result['rules, 2024-25'] = summary(rows) | {'gain': gain_interval(rows)}
        for name, part in (('MDP, 2019-20 to 2023-24', sample(learn, LEARN_GAMES)),
                           ('MDP, 2024-25', sample(check, CHECK_GAMES))):
            tasks = [(game, pattern, True) for game in part]
            result[name] = summary([row for row in pool.map(score_game, tasks, chunksize=2) if row])
    arguments.output.mkdir(parents=True)
    (arguments.output/'metrics.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
