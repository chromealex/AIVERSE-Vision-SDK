import unittest
from dual import reconcile
from score import candidates
import numpy as np


class ParcelModelTests(unittest.TestCase):
    def test_empty_belt_requires_coarse_evidence(self):
        fine = [([20, 20, 44, 44], .99)]
        self.assertEqual(reconcile([], fine), [])
        self.assertEqual(reconcile([([20, 20, 44, 44], .49)], fine), [])

    def test_no_shared_match_for_touching_boxes(self):
        coarse = [([10, 10, 30, 20], .75), ([40, 10, 30, 20], .8)]
        fine = [([11, 10, 30, 20], .74), ([13, 10, 30, 20], .72)]
        result = reconcile(coarse, fine)
        self.assertEqual(len(result), 2)
        self.assertIn([40, 10, 30, 20], result)

    def test_weak_singletons_and_rounding_at_boundary(self):
        self.assertEqual(reconcile([([0, 0, 8, 8], .51)], []), [])
        for box in reconcile([([295, 295, 9, 9], .8)], [([294, 294, 10, 10], .8)]):
            self.assertLessEqual(box[0] + box[2], 304)
            self.assertLessEqual(box[1] + box[3], 304)

    def test_shared_coordinates_at_both_resolutions(self):
        for size in (32, 48):
            p = np.zeros((5, size, size))
            p[0].fill(-20)
            c = size//2
            p[:, c, c] = [3, -.5, -.5, np.log(size/24), np.log(size/32)]
            self.assertEqual(candidates(p)[0][0], [114, 114, 76, 76])


if __name__ == '__main__':
    unittest.main()
