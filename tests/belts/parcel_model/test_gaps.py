import unittest
import torch
from dual import fill_gaps, retry_gaps


class GapTests(unittest.TestCase):
    def setUp(self):
        self.base = [[20, 50, 20, 30], [65, 50, 20, 30]]
        self.first = [[50, 42, 30, 20]]
        self.second = [[224, 42, 30, 20]]

    def test_confirmed_neighbour_preserves_existing_order_and_avoids_duplicates(self):
        result = fill_gaps(self.base, self.first*2, self.second*2)
        self.assertEqual(result, self.base+[[42, 50, 20, 30]])
        self.assertEqual(fill_gaps(result, self.first, self.second), result)
        self.assertEqual(len(self.base), 2)

    def test_reject_weak_evidence_and_unrelated_anchors(self):
        for base in [self.base[:1], self.base[:1]+[[190, 50, 20, 30]],
                     [[9, 50, 32, 30], [65, 50, 32, 30]]]:
            self.assertEqual(fill_gaps(base, self.first, self.second), base)
        self.assertEqual(fill_gaps(self.base, self.first, []), self.base)
        self.assertEqual(fill_gaps(self.base, self.first, self.first), self.base)

    def test_partial_crop_and_no_chained_anchors(self):
        edge = [[20, 0, 20, 30], [65, 0, 20, 30]]
        self.assertEqual(fill_gaps(edge, [[0, 42, 30, 20]], [[274, 42, 30, 20]]), edge)
        base = self.base+[[42, 115, 20, 30]]
        result = fill_gaps(base, self.first+[[82, 42, 30, 20]],
                           self.second+[[192, 42, 30, 20]])
        self.assertEqual(result, base+[[42, 50, 20, 30]])

    def test_only_recheck_eligible_frames(self):
        batch = torch.arange(4*304*304).reshape(4, 1, 304, 304)
        base = [[], self.base, self.base[:1], self.base]
        calls = []
        def detect(images):
            calls.append(images)
            return [[], self.first] if len(calls)==1 else [self.second]
        rows = retry_gaps(batch, base, detect)
        self.assertEqual(rows[:3], base[:3])
        self.assertEqual(rows[3], self.base+[[42, 50, 20, 30]])
        self.assertTrue(torch.equal(calls[0], batch[[1, 3]].transpose(2, 3)))
        self.assertTrue(torch.equal(calls[1], torch.rot90(batch[[3]], -1, (2, 3))))
        self.assertEqual(retry_gaps(batch[:1], [[]], None), [[]])
        self.assertEqual(retry_gaps(batch[:1], [self.base], lambda _: [[]]), [self.base])
