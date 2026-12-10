import unittest
import numpy as np
from bracket import GapWindow, bridge


class BracketTests(unittest.TestCase):
    def setUp(self):
        self.img = np.zeros((304, 304, 3), dtype=np.uint8)
        self.images = [self.img]*3
        self.a, self.b = [5, 5, 20, 20], [35, 5, 20, 20]
        self.rows = [[self.a, self.b], [self.b], [self.a, self.b]]
        self.ts = [0, 83333, 166667]

    def test_isolated_miss_and_image_change(self):
        self.assertEqual(bridge(self.images, self.rows, self.ts), [self.b, self.a])
        changed = self.img.copy()
        changed[5:25, 5:25] = 255
        self.assertEqual(bridge([self.img, changed, self.img], self.rows, self.ts), [self.b])
        self.assertEqual(bridge(self.images, self.rows, [0, 80000, 300000]), [self.b])
        self.assertEqual(bridge(self.images, [self.rows[0], [], self.rows[2]], self.ts), [])

    def test_ambiguity_and_duplicate(self):
        self.assertEqual(bridge(self.images, [self.rows[0], [self.b], [self.a]*2], self.ts), [self.b])
        self.assertEqual(bridge(self.images, [self.rows[0]]*3, self.ts), self.rows[0])

    def test_window_does_not_chain_repairs(self):
        win = GapWindow()
        result = [win.push(self.img, r, i*40000) for i, r in enumerate(self.rows+[[self.b], [self.b]])]
        self.assertEqual(result, [None, None, [self.b, self.a], [self.a, self.b], [self.b]])
        self.assertEqual(len(win.window), 3)
        self.assertEqual(self.rows[1], [self.b])
