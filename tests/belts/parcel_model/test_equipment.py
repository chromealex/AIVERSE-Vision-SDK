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
