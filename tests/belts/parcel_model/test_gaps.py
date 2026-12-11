import unittest
import torch
from dual import corroborate, fill_gaps, retry_gaps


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

    def test_refined_proposal_requires_three_consistent_views(self):
        box = [42, 50, 20, 30]
        base = [[0, 0, 10, 10], [200, 200, 12, 12]]
        def recover(first, second, score):
            return corroborate(base, first, second, [(box, score)])
        self.assertEqual(recover(self.first, self.second, .60), base+[box])
        self.assertEqual(recover(self.first, self.second, .59), base)
        self.assertEqual(recover([], self.second, .80), base)
        self.assertEqual(recover(self.first, [], .80), base)
        # Each view overlaps the original, but they disagree with one another.
        self.assertEqual(recover([[50, 38, 30, 20]], [[224, 46, 30, 20]], .80), base)
        self.assertEqual(len(base), 2)

    def test_consensus_preserves_existing_boxes_and_rejects_nested_crops(self):
        box = [42, 50, 20, 30]
        for base in [[box], [[30, 40, 45, 50]]]:
            self.assertEqual(corroborate(base, self.first, self.second, [(box, .8)]), base)
        result = corroborate([], self.first, self.second, [([45, 50, 20, 30], .7), (box, .9)])
        self.assertEqual(result, [box])

    def test_original_frame_indices_survive_both_retries(self):
        base = [self.base, [], [[0, 0, 10, 10], [200, 200, 12, 12]]]
        replies = iter([[[], self.first], [self.second]])
        box = [42, 50, 20, 30]
        result = retry_gaps(torch.zeros(3, 1, 304, 304), base, lambda _: next(replies),
                            [[], [], [(box, .65)]])
        self.assertEqual(result, [self.base, [], base[2]+[box]])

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
