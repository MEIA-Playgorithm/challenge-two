"""Rebuild the stints of real games: the time in which the same 10 players share the court, and how the score moves."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from study_game_data import read_table  # noqa: E402

FIRST_SEASON, LAST_SEASON = 2019, 2025
QUARTERS, QUARTER_SECONDS, FIVE = 4, 720, 5


def quarter_lineups(rows):
    """Return the lineups of a team in a quarter as (seconds left at the start, players), or None when they are not 5.

    rows holds (seconds left, 'in', 'out' or '', player) in order. A player who acts before he comes in started the
    quarter.
    """
    seen, on_court, moves = set(), set(), {}
    for clock, move, player in rows:
        if player not in seen and move != 'in':
            on_court.add(player)
        seen.add(player)
        if move:
            moves.setdefault(clock, []).append((move, player))
    lineups = [(float(QUARTER_SECONDS), frozenset(on_court))]
    for clock in sorted(moves, reverse=True):
        for move, player in moves[clock]:
            (on_court.add if move == 'in' else on_court.discard)(player)
        if clock >= QUARTER_SECONDS:
            lineups = []
        if clock > 0:
            lineups.append((min(clock, float(QUARTER_SECONDS)), frozenset(on_court)))
    return lineups if all(len(players) == FIVE for _, players in lineups) else None


def shared_stints(home, away):
    """Join the lineups of both teams. Return (seconds left at the start, seconds left at the end, home, away)."""
    starts = sorted({clock for clock, _ in home} | {clock for clock, _ in away}, reverse=True)
    result = []
    for start, end in zip(starts, [*starts[1:], 0.0]):
        ours = [players for clock, players in home if clock >= start][-1]
        theirs = [players for clock, players in away if clock >= start][-1]
        result.append((start, end, ours, theirs))
    return result


def margins_at(played, total, margin, times):
    """Return the home margin after each time. The events are not in order, so the largest total is the last score."""
    order = np.lexsort((total, played))
    played, total, margin = played[order], total[order], margin[order]
    best = np.maximum.accumulate(total)
    # The row where each running maximum was first reached.
    first = np.maximum.accumulate(np.where(np.r_[True, total[1:] > best[:-1]], np.arange(len(total)), 0))
    place = np.searchsorted(played, times, side='right')-1
    return np.where(place >= 0, margin[first[np.maximum(place, 0)]], 0.0)


def read_stints(folder, first=FIRST_SEASON, last=LAST_SEASON):
    """Return 1 row for each stint of the 4 quarters, and the number of quarters found and played."""
    games = read_table(folder, 'games', ['game_id', 'game_date', 'season_start', 'home_team_id', 'away_team_id'])
    games = games[games.season_start.between(first, last)].drop_duplicates('game_id').set_index('game_id')
    players = read_table(folder, 'player_games', ['game_id', 'player_id', 'team_id', 'minutes'])
    players = players[players.game_id.isin(games.index) & (players.minutes > 0)]
    events = read_table(folder, 'play_by_play', ['game_id', 'period', 'clock_seconds_remaining', 'action_type',
                                                 'sub_type', 'player_id', 'order_number', 'score_home', 'score_away'])
    events = events[events.game_id.isin(games.index) & (events.period <= QUARTERS)].copy()
    events['played'] = events.period*QUARTER_SECONDS-events.clock_seconds_remaining
    scores = events[events.score_home.notna() & events.score_away.notna()]
    scores = {game: (rows.played.to_numpy(float), (rows.score_home+rows.score_away).to_numpy(float),
                     (rows.score_home-rows.score_away).to_numpy(float)) for game, rows in scores.groupby('game_id')}
    events['player_id'] = events.player_id.astype(str).str.replace('.0', '', regex=False)
    kind, detail = events.action_type.str.lower(), events.sub_type.fillna('').str.lower()
    # A player on the bench can get one of these.
    bench = kind.isin(['ejection', 'violation']) | (kind.eq('foul') & detail.str.contains('tech'))
    events['move'] = detail.where(kind.eq('substitution'), '')
    acts = events[~bench].merge(players[['game_id', 'player_id', 'team_id']], on=['game_id', 'player_id'])
    acts = acts.sort_values(['game_id', 'team_id', 'period', 'order_number'])
    lineups = {key: quarter_lineups(list(zip(rows.clock_seconds_remaining, rows.move, rows.player_id)))
               for key, rows in acts.groupby(['game_id', 'team_id', 'period'], sort=False)}
    rows, found, played = [], 0, 0
    for info in games.itertuples():
        if info.Index not in scores:
            continue
        for period in range(1, QUARTERS+1):
            played += 1
            home = lineups.get((info.Index, info.home_team_id, period))
            away = lineups.get((info.Index, info.away_team_id, period))
            if not home or not away:
                continue
            found += 1
            stints = shared_stints(home, away)
            times = np.array([period*QUARTER_SECONDS-clock for clock in [*(row[0] for row in stints), 0.0]])
            change = np.diff(margins_at(*scores[info.Index], times))
            rows.extend((info.Index, info.game_date[:10], info.season_start, info.home_team_id, info.away_team_id,
                         period, start, start-end, ours, theirs, points)
                        for (start, end, ours, theirs), points in zip(stints, change) if start > end)
    table = pd.DataFrame(rows, columns=['game', 'day', 'season', 'home', 'away', 'period', 'start', 'seconds', 'ours',
                                        'theirs', 'change'])
    return table, {'quarters_found': found, 'quarters_played': played}
