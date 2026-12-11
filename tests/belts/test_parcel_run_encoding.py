"""Regression cases for row boundaries and confidence-ordered parcel ownership."""
import unittest

import numpy as np

from parcel_instance_masks import encode_instances


class ParcelRuns(unittest.TestCase):
    def test_runs_end_at_row_boundaries(self):
        masks = np.array([[[0, 0, 1], [1, 1, 1], [0, 1, 0]]], dtype=bool)
        self.assertEqual(encode_instances(masks, np.array([.5])), [[2, 1, 3, 3, 7, 1]])

    def test_overlapping_single_column(self):
        masks = np.array([[[1], [1]], [[0], [1]], [[0], [1]]], dtype=bool)
        scores = np.array([.4, .6, .6])
        self.assertEqual(encode_instances(masks, scores), [[1, 1], [], [0, 1]])


if __name__ == '__main__':
    unittest.main()
