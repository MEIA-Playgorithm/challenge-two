import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import study_game_data as study  # noqa: E402


def season(effect):
    """Return 1 season of 30 players, who lose `effect` % of their rate for each extra minute of the game before."""
    rng = np.random.default_rng(1)
    rows = []
    for player in range(30):
        before = 30.0
        for game in range(60):
            minutes = float(rng.integers(24, 37))
            rate = 1-effect/100*(before-30)
            rows.append({'player_id': str(player), 'game_id': f'{game:03}', 'season_start': 2020, 'minutes': minutes,
                         'game_date': pd.Timestamp('2020-11-01')+pd.Timedelta(days=2*game),
                         'points': rate*minutes, 'rebounds_total': 0.0, 'assists': 0.0})
            before = minutes
    return pd.DataFrame(rows)


class StudyGameDataTest(unittest.TestCase):
    def test_finds_a_known_effect_of_tired_players(self):
        found = study.tired_effect(study.tired_rows(season(0.5)), np.random.default_rng(0))
        self.assertAlmostEqual(found['change_percent'], -5, delta=0.5)
        self.assertLess(found['high'], 0)

    def test_finds_no_effect_when_there_is_none(self):
        found = study.tired_effect(study.tired_rows(season(0)), np.random.default_rng(0))
        self.assertAlmostEqual(found['change_percent'], 0, places=6)

    def test_the_first_games_of_a_season_have_no_usual_minutes(self):
        self.assertEqual(study.tired_rows(season(0)).groupby('player_id').size().unique().tolist(), [50])

    def test_margin_reads_the_last_score_of_unsorted_events(self):
        events = pd.DataFrame({'game_id': 'a', 'period': [4, 1, 1, 5], 'score_home': [90, 5, 2, 120],
                               'score_away': [95, 0, 0, 100], 'clock_seconds_remaining': [0, 500, 600, 0]})
        table = study.margins(events)
        self.assertEqual([table.loc['a', block] for block in (0, 1, 11, 12)], [0, 5, 5, -5])

    def test_margin_moves_of_a_known_walk(self):
        rng = np.random.default_rng(2)
        steps = [np.zeros(20000)]
        for _ in range(12):
            steps.append(0.9*steps[-1]+rng.normal(0, 4, 20000))
        moves = study.margin_moves(pd.DataFrame(np.array(steps).T))
        self.assertAlmostEqual(moves['lead_kept'], 0.9, delta=0.01)


if __name__ == '__main__':
    unittest.main()
