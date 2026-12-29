import unittest
from decimal import Decimal

from sample import totals, bounds
from shadow import board, event, forward, latest, score, support


class Study(unittest.TestCase):
    def test_civil(self):
        self.assertEqual(support(40, 12, 17), (28, 28, 40))
        self.assertEqual(support(40, 36, 17), (4, 23, 40))
        self.assertEqual(support(40, 24, 24), (16, 16, 40))
        self.assertEqual(support(40, 3, 17), (37, 37, 40))

    def test_no_peeking(self):
        good = (3, 1, 3.1, {4: 9, 5: 0, 6: 1})
        self.assertEqual(latest([good, (4.1, 2, 5, {})], 4, 4, 6), (1, 'ok'))
        for row, reason in [((3, 2, 4.1, {}), 'clock'), ((3, 2, 3.5, {5: 2}), 'incomplete')]:
            self.assertEqual(latest([good, row], 4, 4, 6), (None, reason))
        self.assertEqual(latest([good], 10, 10, 12), (None, 'age'))
        with self.assertRaises(ValueError):
            latest([good], 5, 4, 6)

    def test_ruler(self):
        def read(old, new, clear=False, stable=True, verified=True, continuous=True):
            return board(old, new, verified=verified, stable=stable,
                         witnessed_clear=clear, continuous=continuous)
        self.assertEqual(read((0, 0), (9, 11), True), ('board candidate', (9, 11)))
        self.assertIsNone(event((9, 11), 10))
        self.assertTrue(event((9, 11), 5))
        self.assertFalse(event((9, 11), 15))
        self.assertEqual(read((0, 0), (2, 2))[0], 'net only')
        self.assertEqual(read((7, 9), (10, 12)), ('net only', (1, 5)))
        self.assertEqual(read((7, 9), (0, 1))[0], 'investigate drop')
        for cause in ('stable', 'verified', 'continuous'):
            self.assertIsNone(read((0, 0), (18, 19), True, **{cause: False})[1])

    def test_rixen(self):
        self.assertEqual(totals(list(range(744)), 8)[0], sum(range(41, 65)))
        self.assertEqual(totals(list(range(744)), 8)[-1], sum(range(713, 737)))
        self.assertEqual(bounds(29, 0, 2), ((0, 0), (2, 2)))
        self.assertEqual(bounds(4, 3, 2), ((1, 2), (0, 1)))

    def test_exact(self):
        result = score([(5, 4.99), (40, 40), (0, 15), (0, 0)])
        self.assertEqual(result['tables'][5]['misses'], 1)
        self.assertEqual(result['tables'][15]['false_alarms'], 1)
        self.assertEqual(result['tables'][40]['hits'], 1)
        self.assertEqual(result['median_ae'], .005)
        self.assertIsNone(score([])['bias'])
        for x in (None, -1, float('nan'), True):
            with self.assertRaises(ValueError):
                score([(x, 0)])

    def test_forward(self):
        run = list(forward([[(4, 5, 7)], [(40, 0, 0), (12, 0, 1), (0, 11, 12)]]))
        self.assertEqual(run[0][1][0][-1], 6)
        shift, cases = run[1]
        self.assertEqual(shift, -2)
        self.assertEqual([r[-1] for r in cases], [0, 0, Decimal('9.5')])


if __name__ == '__main__':
    unittest.main()
