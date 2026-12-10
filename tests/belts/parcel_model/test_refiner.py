import unittest
import torch
from dual import select_refined
from refiner import adjust, patches, ParcelRefiner


class RefinementTests(unittest.TestCase):
    def test_priority_and_suppression(self):
        a, b, c = [0, 0, 30, 30], [2, 0, 30, 30], [32, 0, 30, 30]
        original = [(a, .52), (b, .4), (c, .45)]
        self.assertEqual(select_refined(original, [(a, .60), (b, .89), (c, .69)]), [a])
        self.assertEqual(select_refined(original, [(a, 0), (b, .89), (c, .70)]), [b, c])

    def test_bounds(self):
        self.assertEqual(adjust([290, 0, 14, 14], [0, 0, 0, 0]), [290, 0, 14, 14])
        self.assertEqual(adjust([290, 0, 14, 14], [.5, -.5, 0, 0]), [295, 0, 9, 9])

    def test_noncontiguous_and_missing_frames(self):
        x = torch.zeros(3, 48, 48, 768).permute(0, 3, 1, 2)
        x[2].fill_(2)
        b = [0, 0, 24, 24]
        y = patches(x, [b, b, b], [0, 2, 2])
        torch.testing.assert_close(y.mean((1, 2, 3)), torch.tensor([0., 2., 2.]))
        with self.assertRaises(ValueError):
            patches(x, [b, b], [2, 0])
        model = ParcelRefiner('cpu')
        self.assertEqual(model(x, [[], [], []]), [[], [], []])
        with torch.inference_mode():
            result = model(x, [[(b, .75)], [], [(b, .4)]])
        self.assertEqual(list(map(len, result)), [1, 0, 1])
