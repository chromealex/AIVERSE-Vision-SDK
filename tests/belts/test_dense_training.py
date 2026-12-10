import unittest
import tempfile
from pathlib import Path
import numpy as np
from train_dense_parcels import sorting_samples, training_names, target, target_half


class TrainingTests(unittest.TestCase):
    def test_isolate_development_and_test(self):
        names = [f'images/train/{i}.jpg' for i in range(1638)]
        names += [f'images/val/{i}_count_wugu_a.jpg' for i in range(120)]
        excluded = ['images/val/04_wugu20230215_a.jpg', 'images/test/0_count_wugu_a.jpg']
        a, b = training_names(names+excluded)
        self.assertEqual(set(a+b), set(names))
        with self.assertRaises(ValueError):
            training_names(names[:-1]+[names[0]])

    def test_half_scale_recomputes_centres_and_extents(self):
        row = target(['0 0.1 0.2 0.3 0.2 0.3 0.6 0.1 0.6'])
        for grid, size in [(row,28),(target_half(row),14)]:
            j,i = np.unravel_index(grid[0].argmax(), grid[0].shape)
            _,dx,dy,lw,lh = grid[:,j,i]
            np.testing.assert_allclose([i+.5+dx,j+.5+dy,3*np.exp(lw),5*np.exp(lh)],
                                       np.array([.2,.4,.2,.4])*size,rtol=1e-5)

    def test_refuse_holdout_recording(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder/'names.json').write_text('["file-002.mp4#1172"]')
            with self.assertRaisesRegex(ValueError, 'file-001'):
                sorting_samples(folder)

    def test_empty_tile(self):
        self.assertFalse(target_half(target([])).any())
