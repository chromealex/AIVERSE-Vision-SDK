import unittest

import torch

from zoom import eligible, merge, restore, retry_zoom


class ZoomTests(unittest.TestCase):
    def setUp(self):
        self.base = [[100, 120, 20, 32]]
        self.box = [121, 120, 20, 32]

    def test_require_an_original_anchor_and_room_for_context(self):
        self.assertTrue(eligible(self.base, self.box, .50))
        self.assertFalse(eligible(self.base, self.box, .49))
        self.assertFalse(eligible([], self.box, .90))
        self.assertFalse(eligible(self.base, self.base[0], .90))
        self.assertFalse(eligible([[22, 100, 20, 32]], [1, 100, 20, 32], .90))

    def test_reject_cut_edges_and_map_both_corners(self):
        self.assertIsNone(restore((112, 0), [3, 10, 20, 25]))
        self.assertIsNone(restore((0, 0), [10, 280, 20, 24]))
        self.assertEqual(restore((112, 112), [266, 266, 38, 38]), [280, 280, 24, 24])

    def test_weak_match_needs_two_distinct_crops_and_never_duplicates(self):
        candidate = [(self.box, .65)] * 2
        shifted = [125, 120, 20, 32]
        one = [((0, 0), shifted)]
        self.assertEqual(merge(self.base, candidate, one*2), self.base)
        two = one + [((112, 0), shifted)]
        self.assertEqual(merge(self.base, candidate, two), self.base+[shifted])
        self.assertEqual(len(self.base), 1)

    def test_mapped_box_must_still_align_with_same_neighbour(self):
        proposal = [126, 120, 20, 32]
        self.assertTrue(eligible(self.base, proposal, .80))
        other = [128, 120, 20, 32]
        self.assertEqual(merge(self.base, [(proposal, .8)], [((0, 0), other)]), self.base)

    def test_only_selected_frames_and_bounded_batches(self):
        calls = []
        def detect(batch):
            calls.append(tuple(batch.shape))
            return [[[192, 190, 31, 51]]] * len(batch)
        batch = torch.zeros(4, 3, 304, 304)
        rows = [self.base, [], self.base, self.base]
        result = retry_zoom(batch, rows, [[(self.box, .6)]]*4, detect)
        self.assertEqual(calls, [(8, 3, 304, 304), (4, 3, 304, 304)])
        self.assertEqual(result[1], [])
        self.assertEqual(result[0], self.base+[self.box])
        self.assertEqual(result[0], result[3])
        self.assertEqual(retry_zoom(batch, rows, [[]]*4, None), rows)

    def test_equipment_rejection_survives_zoom_and_remapping(self):
        # A cropped gripper near a genuine parcel can score highly at both scales.
        candidate = [(self.box, .8)]
        batch = torch.zeros(1, 3, 304, 304)
        self.assertEqual(retry_zoom(batch, [self.base], [candidate], None, [[self.box]]),
                         [self.base])
        moved = [123, 120, 20, 32]
        veto = [132, 120, 20, 32]
        self.assertEqual(merge(self.base, candidate, [((0, 0), moved)]), self.base+[moved])
        self.assertEqual(merge(self.base, candidate, [((0, 0), moved)], [veto]), self.base)
