import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import study_substitutions as study  # noqa: E402

PATTERN = (5.0, 4.2, 1.5, 1.7, 3.3, 3.9, 4.9, 4.0, 1.7, 1.9, 3.4, 4.0)
MINUTES = [36.0, 34.0, 33.0, 30.0, 28.0, 25.0, 20.0, 18.0, 16.0]


def game(order):
    return study.RealGame(2024, 3, MINUTES, [i < 5 for i in range(9)], [1.0]*9, [frozenset(five) for five in order])


class StudySubstitutionsTest(unittest.TestCase):
    def test_rebuilds_the_lineups_of_a_quarter(self):
        events = [(700, '', 'a'), (650, '', 'b'), (640, '', 'c'), (630, '', 'd'), (400, 'out', 'e'), (400, 'in', 'f'),
                  (390, '', 'f'), (100, 'out', 'a'), (100, 'in', 'e')]
        first, second, third = study.quarter_lineups(events)
        self.assertEqual(first, set('abcde'))
        self.assertEqual(second, set('abcdf'))
        self.assertEqual(third, set('abcdf'))

    def test_gives_no_lineup_when_a_starter_does_nothing(self):
        self.assertIsNone(study.quarter_lineups([(700, '', player) for player in 'abcd']))

    def test_the_blocks_fill_a_game(self):
        self.assertEqual(sum(study.whole_blocks(MINUTES)), 60)

    def test_every_order_spends_the_same_blocks(self):
        blocks = study.whole_blocks(MINUTES)
        simple = study.most_blocks_left(blocks, [i < 5 for i in range(9)])
        usual = study.build_timeline([4*value for value in blocks], [i < 5 for i in range(9)], 4, 5, 3, PATTERN)
        for order in (simple, usual, study.mdp_order(usual, game(usual), 0.5, 0.05)):
            self.assertEqual([sum(i in lineup for lineup in order) for i in range(9)], blocks)

    def test_a_large_order_bonus_keeps_the_usual_order(self):
        usual = study.build_timeline([4*value for value in study.whole_blocks(MINUTES)], [i < 5 for i in range(9)], 4, 5,
                                     3, PATTERN)
        order = study.mdp_order(usual, game(usual), 0.15, 100.0)
        self.assertEqual(study.shape(order, game(usual))[0], 1.0)


if __name__ == '__main__':
    unittest.main()
