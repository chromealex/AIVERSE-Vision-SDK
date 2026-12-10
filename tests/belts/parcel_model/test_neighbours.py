import unittest
from neighbours import aligned, distinct, recover


class NeighbourTests(unittest.TestCase):
    def setUp(self):
        self.anchor = [50, 50, 24, 36]
        self.next = [74, 50, 24, 36]

    def check(self, boxes, anchor=None, split=1, score=.80):
        boxes = [self.anchor] + boxes[:split] + [self.anchor] + boxes[split:]
        split += 1
        before = [(b, .65) for b in boxes]
        after = [(b, score) for b in boxes]
        return recover([self.anchor] if anchor is None else anchor, split, before, after)

    def test_requires_anchor_and_two_scales(self):
        pair = [self.next, self.next]
        self.assertEqual(self.check(pair, []), [])
        self.assertEqual(self.check(pair, split=2), [self.anchor])
        self.assertEqual(self.check(pair, score=.69), [self.anchor])
        self.assertEqual(self.check(pair), [self.anchor, self.next])

    def test_single_scale_duplicate_is_not_support(self):
        other = [175, 40, 24, 36]
        self.assertEqual(self.check([self.next, self.next, other], split=2), [self.anchor])

    def test_no_chain_or_displacement(self):
        third = [98, 50, 24, 36]
        boxes = [self.anchor, self.next, third]
        self.assertEqual(self.check(boxes*2, split=3), [self.anchor, self.next])

    def test_containment_and_alignment(self):
        self.assertFalse(distinct([54, 60, 6, 8], self.anchor))
        self.assertFalse(aligned([75, 86, 24, 36], self.anchor))
        self.assertFalse(aligned([75, 50, 80, 36], self.anchor))
        self.assertTrue(aligned([52, 86, 24, 36], self.anchor))

    def test_clipped_and_inconsistent(self):
        edge = [3, 50, 24, 36]
        anchor = [[24, 50, 24, 36]]
        self.assertEqual(self.check([edge, edge], anchor), anchor)
        with self.assertRaises(ValueError):
            recover(anchor, 1, [(edge, .65)]*2, [])
