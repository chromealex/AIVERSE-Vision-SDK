import unittest
import torch
from equipment import descriptors, EquipmentFilter


class EquipmentTests(unittest.TestCase):
    def test_batch_alignment_and_empty_rows(self):
        features = torch.zeros(3, 48, 48, 768).permute(0, 3, 1, 2)
        f = EquipmentFilter()
        features[0] = f.robot[0, :, None, None]
        features[2] = f.parcel[0, :, None, None]
        b = [0, 0, 30, 48]
        c = [250, 262, 54, 42]
        self.assertEqual(f(features, [[b], [], [b, c]]), [[], [], [b, c]])
        self.assertEqual(f(features, [[], [], []]), [[], [], []])
        with self.assertRaises(ValueError):
            f(features, [[]])

    def test_recovery_requires_both_scales_and_parcel_appearance(self):
        f = EquipmentFilter()
        features = torch.zeros(5, 768, 48, 48)
        features[:3] = f.parcel[0, :, None, None]
        features[3] = f.robot[0, :, None, None]
        a, b = [12, 12, 30, 30], [14, 12, 30, 30]
        pair = [(a, .5), (b, .7)]
        rows = [pair, pair, pair, pair, pair]
        kept = [[], [a], [], [], []]
        self.assertEqual(f.restore(features, kept, [1, 1, 2, 1, 1], rows),
                         [[b], [a], [], [], []])
        self.assertEqual(kept, [[], [a], [], [], []])
        f.robot = f.parcel.clone()
        self.assertEqual(f.restore(features[:1], [[]], [1], [pair]), [[]])

    def test_recovery_ignores_invalid_or_unrelated_support(self):
        f = EquipmentFilter()
        features = f.parcel[0, :, None, None].expand(4, 768, 48, 48)
        a, b = [20, 20, 32, 32], [100, 100, 32, 32]
        rows = [[], [(a, .6), (a, 0)], [(a, .6), (b, .7)], [(a, .2), (a, .2)]]
        self.assertEqual(f.restore(features, [[]] * 4, [0, 1, 1, 1], rows), [[]] * 4)

    def test_uncertain_or_unseen_material_is_retained(self):
        f = EquipmentFilter()
        f.parcel = f.robot.clone()
        features = torch.zeros(2, 768, 48, 48)
        features[0] = f.robot[0, :, None, None]
        rows = [[[20, 30, 40, 50]], [[0, 0, 20, 24]]]
        self.assertEqual(f(features, rows), rows)

    @unittest.skipUnless(torch.backends.mps.is_available(), 'Requires Metal')
    def test_metal_noncontiguous_features(self):
        x = torch.randn(3, 48, 48, 768).permute(0, 3, 1, 2)
        rows = [[[10, 40, 27, 38]], [], [[270, 10, 34, 18], [0, 0, 15, 15]]]
        torch.testing.assert_close(descriptors(x.to('mps'), rows), descriptors(x, rows),
                                   atol=.0001, rtol=.0001)
