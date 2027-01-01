"""Measure 2 facts of real games that the decisions use, and save them in a new folder.

1. Tired players: how the production per minute changes after a game with more minutes than usual.
2. The score: how the margin moves in 4 minutes, and how long the starters play in close games.

Run from the repository root: python scripts/study_game_data.py reports/game_data
It reads data/processed/ and only the seasons 2019-20 to 2024-25, so the test season takes no part.
"""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

FIRST_SEASON, LAST_SEASON = 2019, 2024
# The production of docs/GAME_PLAN.md.
REBOUND, ASSIST = 1.2, 1.5
BLOCK_SECONDS = 240
BLOCKS = 12
# A player needs 10 earlier games in the season with 20 minutes on average, and 10 minutes in the game.
EARLIER_GAMES, USUAL_MINUTES, PLAYED_MINUTES = 10, 20, 10
DRAWS = 1000
MARGIN_GROUPS = {'1-5': (1, 5), '6-10': (6, 10), '11-15': (11, 15), '16-20': (16, 20), '21+': (21, 200)}


class Parts(io.RawIOBase):
    """Read the parts of a split file as 1 file."""

    def __init__(self, paths):
        self.files = [open(path, 'rb') for path in paths]

    def readable(self):
        return True

    def readinto(self, buffer):
        while self.files:
            data = self.files[0].read(len(buffer))
            if data:
                buffer[:len(data)] = data
                return len(data)
            self.files.pop(0).close()
        return 0


def read_table(folder, name, columns):
    whole = folder/f'{name}.csv'
    paths = [whole] if whole.exists() else sorted(folder.glob(f'{name}.csv.part-*'))
    if not paths:
        raise SystemExit(f'No {name}.csv in {folder}. Run scripts/prepare_data.py first.')
    return pd.read_csv(io.BufferedReader(Parts(paths), 1 << 20), usecols=columns,
                       dtype={'game_id': str, 'player_id': str}, low_memory=False)


def tired_rows(players):
    """Return 1 row for each player game: extra minutes in the game before, and the change of the rate now, in %.

    The usual minutes and the usual rate come from the earlier games of the season.
    """
    rows = players[players.minutes > 0].sort_values(['player_id', 'season_start', 'game_date', 'game_id']).copy()
    rows['production'] = rows.points+REBOUND*rows.rebounds_total+ASSIST*rows.assists
    season = rows.groupby(['player_id', 'season_start'])
    earlier = season.cumcount()
    minutes = season.minutes.cumsum()-rows.minutes
    production = season['production'].cumsum()-rows['production']
    usual_minutes = minutes/earlier.where(earlier > 0)
    usual_rate = production/minutes.where(minutes > 0)
    rows['extra_before'] = season.minutes.shift(1)-usual_minutes
    rows['rate_change'] = 100*(rows['production']/rows.minutes/usual_rate-1)
    rows['days'] = (rows.game_date.dt.normalize()-season.game_date.shift(1).dt.normalize()).dt.days
    kept = (earlier >= EARLIER_GAMES) & (usual_minutes >= USUAL_MINUTES) & (rows.minutes >= PLAYED_MINUTES)
    return rows[kept & (usual_rate > 0)]


def tired_effect(rows, rng):
    """Return the change of the rate (%) for 10 extra minutes in the game before, inside each player season.

    The interval comes from random draws of players.
    """
    keys = [rows.player_id, rows.season_start]
    x = rows.extra_before-rows.extra_before.groupby(keys).transform('mean')
    y = rows.rate_change-rows.rate_change.groupby(keys).transform('mean')
    sums = pd.DataFrame({'player': rows.player_id, 'xy': x*y, 'xx': x*x}).groupby('player').sum().to_numpy()
    draws = []
    for _ in range(DRAWS):
        xy, xx = sums[rng.integers(0, len(sums), len(sums))].sum(axis=0)
        draws.append(10*xy/xx)
    low, high = np.percentile(draws, [2.5, 97.5])
    xy, xx = sums.sum(axis=0)
    return {'player_games': len(rows), 'change_percent': float(10*xy/xx), 'low': float(low), 'high': float(high)}


def margins(events):
    """Return the home margin of each game (row) after 0, 4, 8, ... 48 minutes (columns)."""
    events = events[(events.period <= 4) & events.score_home.notna() & events.score_away.notna()].copy()
    events['played'] = events.period*720-events.clock_seconds_remaining
    events['margin'] = events.score_home-events.score_away
    events['total'] = events.score_home+events.score_away
    columns = {}
    for block in range(1, BLOCKS+1):
        # The events of the source are not in order. The score only grows, so the largest total is the last score.
        before = events[events.played <= BLOCK_SECONDS*block]
        columns[block] = before.loc[before.groupby('game_id').total.idxmax()].set_index('game_id').margin
    table = pd.DataFrame(columns).dropna()
    table.insert(0, 0, 0.0)
    return table


def margin_moves(table):
    """Return the spread of the margin in 1 block, and the share of the lead that stays."""
    now = table.iloc[:, 1:-1].to_numpy().ravel()
    change = np.diff(table.to_numpy(), axis=1)
    slope = np.cov(now, change[:, 1:].ravel())[0, 1]/now.var(ddof=1)
    return {'games': len(table), 'spread_points': float(np.sqrt((change**2).mean())), 'lead_kept': float(1+slope)}


def starter_minutes(players):
    """Return the mean minutes of the starters by the final margin of the game."""
    starters = players[players.starting_position.fillna('').str.strip().ne('')]
    starters = starters[starters.groupby('game_id').player_id.transform('size') == 10]
    margin = (starters.home_score-starters.away_score).abs()
    return {name: float(starters.minutes[margin.between(low, high)].mean())
            for name, (low, high) in MARGIN_GROUPS.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--data', type=Path, default=Path('data/processed'))
    arguments = parser.parse_args()
    if arguments.output.exists():
        raise SystemExit(f'{arguments.output} exists. Choose a new folder.')

    games = read_table(arguments.data, 'games', ['game_id', 'game_date', 'season_start', 'home_score', 'away_score'])
    games = games[games.season_start.between(FIRST_SEASON, LAST_SEASON)]
    games['game_date'] = pd.to_datetime(games.game_date)
    columns = ['game_id', 'player_id', 'minutes', 'starting_position', 'points', 'assists', 'rebounds_total']
    players = read_table(arguments.data, 'player_games', columns).merge(games, on='game_id')
    events = read_table(arguments.data, 'play_by_play',
                        ['game_id', 'period', 'score_home', 'score_away', 'clock_seconds_remaining'])
    events = events[events.game_id.isin(games.game_id)]

    rows, rng = tired_rows(players), np.random.default_rng(42)
    result = {
        'seasons': [FIRST_SEASON, LAST_SEASON],
        'tired': {'all games': tired_effect(rows, rng), 'back-to-back': tired_effect(rows[rows.days == 1], rng)},
        'margin': margin_moves(margins(events)),
        'starter_minutes': starter_minutes(players),
    }
    arguments.output.mkdir(parents=True)
    (arguments.output/'metrics.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
