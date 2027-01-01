import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import study_trades as study  # noqa: E402

SWAP = 20


def season():
    """Return 40 games of the teams A and B, who swap the players a0 and b0 after 20 games.

    Each team has 8 players with 30 minutes. a0 makes 30 units of production each game, and the others 15. Team A wins
    each game by 5 points before the swap and loses by 5 after it.
    """
    games, players = [], []
    for index in range(2*SWAP):
        swapped = index >= SWAP
        home, away = ('A', 'B') if index % 2 else ('B', 'A')
        margin = (-5 if swapped else 5)*(1 if home == 'A' else -1)
        day = pd.Timestamp('2020-11-01')+pd.Timedelta(days=index)
        games.append({'game_id': f'{index:03}', 'season_start': 2020, 'game_date': day, 'home_team_id': home,
                      'away_team_id': away, 'home_score': 100+margin, 'away_score': 100})
        for name in [f'{team}{number}' for team in 'ab' for number in range(8)]:
            team = name[0].upper()
            if swapped and name in ('a0', 'b0'):
                team = 'B' if team == 'A' else 'A'
            players.append({'game_id': f'{index:03}', 'season': 2020, 'day': day, 'player_id': name, 'team_id': team,
                            'minutes': 30.0, 'production': 30.0 if name == 'a0' else 15.0})
    return pd.DataFrame(games), pd.DataFrame(players)


class StudyTradesTest(unittest.TestCase):
    def setUp(self):
        self.games, self.players = season()
        self.events = study.events_of(study.moves_of(self.players))

    def test_finds_the_moves_of_both_teams(self):
        moves = study.moves_of(self.players)
        self.assertEqual({(move['player_id'], move['old'], move['new']) for move in moves},
                         {('a0', 'A', 'B'), ('b0', 'B', 'A')})
        self.assertEqual([(team, len(own)) for _, team, own in self.events], [('A', 2), ('B', 2)])

    def test_the_predicted_change_uses_only_the_games_before_the_move(self):
        rows = study.compare(self.events, self.players, study.adjusted_margins(self.games), 0.1).set_index('team_id')
        # 15 more production on 1 of 8 equal shares of 240 minutes.
        self.assertAlmostEqual(rows.loc['B', 'predicted'], 0.1*15)
        self.assertAlmostEqual(rows.loc['A', 'predicted'], -0.1*15)
        self.assertAlmostEqual(rows.loc['A', 'real'], -10)
        later = self.players.copy()
        later.loc[later.day >= self.games.game_date[SWAP], 'production'] *= 3
        again = study.compare(self.events, later, study.adjusted_margins(self.games), 0.1).set_index('team_id')
        self.assertAlmostEqual(again.loc['B', 'predicted'], rows.loc['B', 'predicted'])

    def test_the_value_uses_only_the_games_until_the_last_day_before_the_move(self):
        players = self.players.assign(season_start=2020, plus_minus=0.0, points=self.players.production,
                                      **{stat: 0.0 for stat in study.STATS if stat != 'points'})
        margins = study.adjusted_margins(self.games)
        rows = study.compare(self.events, players, margins, 1.0, study.Values(players)).set_index('team_id')
        self.assertGreater(rows.loc['B', 'predicted'], 0)
        self.assertAlmostEqual(rows.loc['A', 'predicted'], -rows.loc['B', 'predicted'])
        later = players.copy()
        later.loc[later.day >= self.games.game_date[SWAP], 'points'] *= 3
        again = study.compare(self.events, later, margins, 1.0, study.Values(later)).set_index('team_id')
        self.assertAlmostEqual(again.loc['B', 'predicted'], rows.loc['B', 'predicted'])

    def test_the_scores_find_a_known_slope(self):
        rng = np.random.default_rng(0)
        predicted = rng.normal(0, 1, 200)
        rows = pd.DataFrame({'season': 2020, 'team_id': range(200), 'predicted': predicted,
                             'real': 2*predicted+rng.normal(0, 0.1, 200)})
        found = study.bootstrap(rows, rng, 50)
        self.assertAlmostEqual(found['slope']['value'], 2, delta=0.05)
        self.assertGreater(found['error_gain']['low'], 0)


if __name__ == '__main__':
    unittest.main()
