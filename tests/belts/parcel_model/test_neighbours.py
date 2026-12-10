import unittest
from neighbours import aligned, distinct, recover


class NeighbourTests(unittest.TestCase):
    def setUp(self):
        self.anchor = [50, 50, 24, 36]
        self.next = [74, 50, 24, 36]
        self.scene = [[20, 200, 36, 54], [80, 200, 36, 54], [160, 200, 36, 54]]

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

    def test_geometry_consensus_recovers_weaker_pair(self):
        left = [73, 50, 24, 36]
        right = [75, 50, 24, 36]
        boxes = [self.anchor, left, self.anchor, right]
        raw = [(b, .65 if b == self.anchor else .4) for b in boxes]
        checked = [(b, .8 if b == self.anchor else .64) for b in boxes]
        self.assertEqual(recover(self.scene + [self.anchor], 2, raw, checked), self.scene + [self.anchor, self.next])
        self.assertEqual(recover(self.scene + [self.anchor], 2, raw, checked, geometry=False), self.scene + [self.anchor])
        for count in range(3):
            sparse = self.scene[:count] + [self.anchor]
            self.assertEqual(recover(sparse, 2, raw, checked), sparse)
        # Corrected boxes agree but a raw box covers a different area.
        raw[3] = ([83, 50, 24, 36], .4)
        self.assertEqual(recover(self.scene + [self.anchor], 2, raw, checked), self.scene + [self.anchor])

    def test_consensus_cannot_seed_a_chain_or_replace_an_existing_box(self):
        third = [98, 50, 24, 36]
        boxes = [self.anchor, self.next, third] * 2
        raw = [(b, .65 if b == self.anchor else .4) for b in boxes]
        checked = [(b, .8 if b == self.anchor else .64) for b in boxes]
        self.assertEqual(recover(self.scene + [self.anchor], 3, raw, checked), self.scene + [self.anchor, self.next])
        existing = [76, 50, 23, 36]
        self.assertEqual(recover(self.scene + [self.anchor, existing], 3, raw, checked),
                         self.scene + [self.anchor, existing])

    def test_two_moderate_scores_cannot_confirm_a_gripper(self):
        # Rounded proposal scores from the overhead sorting regression.
        # The anchor is synthetic. No absolute image coordinates are used.
        a = [50, 50, 30, 40]
        raw = [(a, .65), ([80, 51, 29, 42], .471),
               (a, .65), ([80, 52, 31, 52], .370)]
        checked = [(a, .8), ([80, 50, 29, 43], .632),
                   (a, .8), ([80, 50, 30, 51], .585)]
        self.assertEqual(recover(self.scene + [a], 2, raw, checked), self.scene + [a])
        checked[1] = (checked[1][0], .67)
        self.assertEqual(recover(self.scene + [a], 2, raw, checked), self.scene + [a, [80, 50, 30, 47]])

    def test_weak_pair_cannot_establish_largest_parcel(self):
        big = [74, 50, 36, 50]
        base = [[20, 200, 20, 30], [80, 200, 20, 30], [160, 200, 20, 30], self.anchor]
        raw = [(self.anchor, .65), (big, .4)] * 2
        checked = [(self.anchor, .8), (big, .64)] * 2
        self.assertEqual(recover(base, 2, raw, checked), base)
        larger = self.scene + [self.anchor]
        self.assertEqual(recover(larger, 2, raw, checked), larger + [big])
