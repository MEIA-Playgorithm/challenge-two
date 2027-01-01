"""Check the trade valuation on real players who changed team in the middle of a season, and save the results.

Run from the repository root: python scripts/study_trades.py reports/trades_new
It reads data/processed/ and only the seasons 2019-20 to 2024-25, so the test season takes no part.

For each team that lost or won players, it compares 2 numbers:
1. Predicted: the change of the usual rotation with the players who came and without the ones who left, in points of
   margin. The price is the value of each player, as on the Trades page. --price production gives the older price.
2. Real: the mean margin in the games after the move minus the one in the games before it. The margin leaves out the
   home court and the strength of the opponent.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'backend'/'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from features.player_value import value_before  # noqa: E402
from features.usual_rotation import TEAM_MINUTES, usual_production  # noqa: E402
from study_game_data import ASSIST, REBOUND, read_table  # noqa: E402

FIRST_SEASON, LAST_SEASON = 2019, 2024
# A move counts when the player has 5 games and 12 minutes on average for both teams.
MOVE_GAMES, MOVE_MINUTES = 5, 12
# The windows: at most 20 games of the team before and after its moves, and at least 10.
WINDOW, FEWEST_GAMES = 20, 10
# Moves of a team less than 14 days apart are 1 event.
SAME_EVENT_DAYS = 14
DRAWS = 5000
# The points of margin for 1 unit of each price: the coefficient of diff_lineup_value in the game_result model of 31
# December 2026, and the one of diff_plan in the model of 30 December.
WEIGHTS = {'value': 0.8511, 'production': 0.0247}
STATS = ['points', 'rebounds_total', 'assists', 'field_goals_made', 'field_goals_attempted', 'free_throws_made',
         'free_throws_attempted', 'steals', 'blocks', 'turnovers']


def adjusted_margins(games):
    """Return 1 row for each team and game: its margin without the home court and the strength of the opponent.

    The strength of an opponent is its mean margin in the season.
    """
    margin = games.home_score-games.away_score
    rows = pd.concat([
        pd.DataFrame({'game_id': games.game_id, 'season': games.season_start, 'day': games.game_date,
                      'team_id': games[f'{side}_team_id'], 'opponent_id': games[f'{other}_team_id'],
                      'margin': sign*margin, 'home': sign})
        for side, other, sign in (('home', 'away', 1), ('away', 'home', -1))], ignore_index=True)
    rows['margin'] -= rows.home*rows.season.map(rows[rows.home == 1].groupby('season').margin.mean())
    strength = rows.groupby(['season', 'team_id']).margin.mean().rename('strength')
    rows = rows.join(strength, on=['season', 'opponent_id'])
    rows['margin'] += rows.strength
    return rows.sort_values(['day', 'game_id'])


def moves_of(players):
    """Return the moves: the player, the team that he left, his new team, and the days of the 2 games around it."""
    moves = []
    for (season, player), games in players.groupby(['season', 'player_id']):
        if games.team_id.nunique() < 2:
            continue
        stint = (games.team_id != games.team_id.shift()).cumsum()
        stints = [part for _, part in games.groupby(stint)]
        for before, after in zip(stints, stints[1:]):
            real = [len(part) >= MOVE_GAMES and part.minutes.mean() >= MOVE_MINUTES for part in (before, after)]
            if all(real):
                last = before.tail(WINDOW)
                moves.append({'season': season, 'player_id': player, 'old': before.team_id.iloc[0],
                              'new': after.team_id.iloc[0], 'last_day': before.day.iloc[-1],
                              'first_day': after.day.iloc[0], 'line': (last.minutes.mean(), last.production.mean())})
    return moves


def events_of(moves):
    """Return the events: (season, team, moves), with the moves of a team that are close in time together."""
    by_team = {}
    for move in moves:
        for team in (move['old'], move['new']):
            by_team.setdefault((move['season'], team), []).append(move)
    events = []
    for (season, team), own in sorted(by_team.items()):
        own.sort(key=lambda move: move['last_day'])
        group = [own[0]]
        for move in own[1:]:
            if (move['last_day']-group[-1]['last_day']).days <= SAME_EVENT_DAYS:
                group.append(move)
            else:
                events.append((season, team, group))
                group = [move]
        events.append((season, team, group))
    return events


class Values:
    """The value of a player before a day, from his games of the season and the one before it."""

    def __init__(self, players):
        self.games = dict(iter(players.groupby('player_id')))

    def line(self, player, season, day, minutes):
        """Return his minutes and his part of the value of the team, which usual_production turns into a mean."""
        games = self.games[player]
        value = value_before(games[games.day <= day], season)
        return minutes, minutes*value/TEAM_MINUTES


def compare(events, players, margins, weight, values=None):
    """Return 1 row for each event with enough games: the predicted and the real change of the margin.

    values gives the price of each player on the last day before the event. Without it, the price is his production.
    """
    players_of = dict(iter(players.groupby(['season', 'team_id'])))
    margins_of = dict(iter(margins.groupby(['season', 'team_id'])))
    rows = []
    for season, team, moves in events:
        own = margins_of[(season, team)]
        before = own[own.day <= min(move['last_day'] for move in moves)].tail(WINDOW)
        after = own[own.day >= max(move['first_day'] for move in moves)].head(WINDOW)
        if min(len(before), len(after)) < FEWEST_GAMES:
            continue
        games = players_of[(season, team)]
        window = games[games.game_id.isin(before.game_id)].groupby('player_id')
        lines = window[['minutes', 'production']].mean()[window.size() >= MOVE_GAMES]
        old_lines = {player: (line.minutes, line.production) for player, line in lines.iterrows()}
        new_lines = dict(old_lines)
        for move in moves:
            if move['old'] == team:
                new_lines.pop(move['player_id'], None)
            else:
                new_lines[move['player_id']] = move['line']
        if values is not None:
            day = min(move['last_day'] for move in moves)
            old_lines, new_lines = ({player: values.line(player, season, day, line[0]) for player, line in lines.items()}
                                    for lines in (old_lines, new_lines))
        old, new = usual_production(list(old_lines.values())), usual_production(list(new_lines.values()))
        if old is None or new is None:
            continue
        rows.append({'season': int(season), 'team_id': str(team), 'day': str(before.day.iloc[-1].date()),
                     'players_in': sum(move['new'] == team for move in moves),
                     'players_out': sum(move['old'] == team for move in moves),
                     'predicted': weight*(new-old), 'real': after.margin.mean()-before.margin.mean()})
    return pd.DataFrame(rows)


def scores(rows):
    predicted, real = rows.predicted.to_numpy(), rows.real.to_numpy()
    slope, _ = np.polyfit(predicted, real, 1)
    return {'correlation': float(np.corrcoef(predicted, real)[0, 1]), 'slope': float(slope),
            'right_sign': float(np.mean(np.sign(predicted) == np.sign(real))),
            'error': float(np.abs(real-predicted).mean()), 'error_no_change': float(np.abs(real).mean())}


def bootstrap(rows, rng, draws=DRAWS):
    """Return the scores with their 95% intervals. Each draw takes whole team seasons, with repeats.

    error_gain is the mean error of "no change" minus the one of the prediction. Above 0, the prediction is better.
    """
    parts = [part for _, part in rows.groupby(['season', 'team_id'])]
    drawn = []
    for _ in range(draws):
        found = scores(pd.concat([parts[i] for i in rng.integers(0, len(parts), len(parts))]))
        drawn.append(found | {'error_gain': found['error_no_change']-found['error']})
    whole = scores(rows)
    whole['error_gain'] = whole['error_no_change']-whole['error']
    table = pd.DataFrame(drawn)
    return {name: {'value': value, 'low': float(table[name].quantile(0.025)), 'high': float(table[name].quantile(0.975))}
            for name, value in whole.items()}


def load(folder):
    games = read_table(folder, 'games', ['game_id', 'game_type', 'game_date', 'season_start', 'home_team_id',
                                         'away_team_id', 'home_score', 'away_score'])
    # The value of a player also reads the season before.
    games = games[games.season_start.between(FIRST_SEASON-1, LAST_SEASON) & (games.game_type == 'Regular Season')].copy()
    games['game_date'] = pd.to_datetime(games.game_date).dt.normalize()
    players = read_table(folder, 'player_games', ['game_id', 'player_id', 'team_id', 'minutes', 'plus_minus_points',
                                                  *STATS]).rename(columns={'plus_minus_points': 'plus_minus'})
    players = players[players.game_id.isin(games.game_id) & (players.minutes > 0)].copy()
    found = games.set_index('game_id')
    players['season'], players['day'] = players.game_id.map(found.season_start), players.game_id.map(found.game_date)
    players['production'] = players.points+REBOUND*players.rebounds_total+ASSIST*players.assists
    players['season_start'], players['plus_minus'] = players.season, players.plus_minus.fillna(0)
    return games, players.sort_values(['day', 'game_id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('output', type=Path, help='a new folder for the results')
    parser.add_argument('--data', type=Path, default=Path('data/processed'))
    parser.add_argument('--price', choices=WEIGHTS, default='value')
    parser.add_argument('--weight', type=float, help='points of margin for 1 unit of the price')
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f'{args.output} exists. Choose a new folder.')
    games, players = load(args.data)
    values = Values(players) if args.price == 'value' else None
    weight = args.weight or WEIGHTS[args.price]
    games, players = (table[table[season] >= FIRST_SEASON] for table, season in ((games, 'season_start'), (players, 'season')))
    moves = moves_of(players)
    rows = compare(events_of(moves), players, adjusted_margins(games), weight, values)
    results = {'seasons': [FIRST_SEASON, LAST_SEASON], 'price': args.price, 'weight': weight, 'moves': len(moves), 'events': len(rows),
               'mean_size_predicted': float(rows.predicted.abs().mean()),
               'mean_size_real': float(rows.real.abs().mean()), **bootstrap(rows, np.random.default_rng(42))}
    args.output.mkdir(parents=True)
    rows.round(3).to_csv(args.output/'events.csv', index=False)
    (args.output/'metrics.json').write_text(json.dumps(results, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
