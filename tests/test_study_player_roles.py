import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import study_player_roles as study  # noqa: E402


def games(changes=()):
    """Return 14 games of 1 team with 3 players. The star misses the last 2. changes: (row filter, column, value)."""
    rows = []
    for game in range(14):
        for player, minutes in (('star', 36.0), ('guard', 20.0), ('bench', 10.0)):
            if player == 'star' and game >= 12:
                continue
            rows.append({'player_id': player, 'team_id': 1, 'game_id': f'{game:02}', 'season_start': 2022,
                         'day': pd.Timestamp('2022-11-01')+pd.Timedelta(days=game), 'starting_position': 'G',
                         'min': minutes, 'fga': 10.0, 'tpa': 4.0, 'fta': 2.0, 'reb': 5.0, 'ast': 3.0, 'stl': 1.0,
                         'blk': 1.0, 'tov': 1.0, 'pts': 12.0})
    table = pd.DataFrame(rows)
    for game, column, value in changes:
        table.loc[table.game_id == game, column] = value
    return table


class StudyPlayerRolesTest(unittest.TestCase):
    def test_the_state_before_a_game_does_not_read_the_game(self):
        columns = [*[f'known_{name}' for name in study.TOTALS.values()], 'usual', 'position', 'earlier']
        before = study.earlier_state(games(), {})
        after = study.earlier_state(games([('07', 'ast', 99.0), ('07', 'min', 48.0), ('07', 'starting_position', 'C')]), {})
        early = before.game_id <= '07'
        pd.testing.assert_frame_equal(before.loc[early, columns], after.loc[early, columns])
        self.assertFalse(before.loc[~early, columns].equals(after.loc[~early, columns]))

    def test_a_missing_player_counts_only_in_the_first_game_that_he_misses(self):
        missing = study.missing_games(study.earlier_state(games(), {}))
        self.assertEqual(list(zip(missing.player_id, missing.next_game)), [('star', '12')])

    def test_finds_3_clear_groups_and_calls_them_stable(self):
        rng = np.random.default_rng(0)
        x = np.vstack([centre+rng.normal(size=(60, 2))/4 for centre in ([0, 0], [4, 0], [0, 4])])
        results = study.compare_methods(x, rng)
        self.assertEqual(study.choose_k(results), 3)
        three = next(r for r in results if r['method'] == 'k-means' and r['k'] == 3)
        self.assertGreater(three['rand_halves'], 0.99)

    def test_no_stable_k_gives_no_choice(self):
        self.assertIsNone(study.choose_k([{'method': 'k-means', 'k': 3, 'silhouette': 0.9, 'rand_halves': 0.5}]))

    def test_the_interval_holds_the_mean(self):
        days = np.repeat(np.arange(30), 5)
        values = np.random.default_rng(1).normal(1, 1, 150)
        found = study.day_interval(values, days, np.random.default_rng(2))
        self.assertLess(found['low'], found['mean'])
        self.assertLess(found['mean'], found['high'])


if __name__ == '__main__':
    unittest.main()
