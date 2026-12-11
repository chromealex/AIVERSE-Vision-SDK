import unittest

from backend import mirror_agreement, unmirror_pose


class MirrorAgreementTests(unittest.TestCase):
    def test_requires_corresponding_joints_across_the_body(self):
        points = {5:(10,10), 6:(30,10), 7:(8,20), 8:(34,21), 13:(9,40), 14:(29,42)}
        reflected = {j + (1 if j % 2 else -1): xy for j, xy in points.items()}
        self.assertFalse(mirror_agreement(points, reflected))
        self.assertTrue(mirror_agreement(points, points))
        self.assertFalse(mirror_agreement(points, {j:p for j,p in points.items() if j != 13}))

    def test_unmirror_asymmetric_full_and_partial_skeleton(self):
        points = {i: (2*i+1, 3*i+2) for i in range(17)}
        # Explicit partner list is independent of the production lookup.
        expected = {0: (98, 2)}
        for left, right in [(1,2), (3,4), (5,6), (7,8), (9,10), (11,12), (13,14), (15,16)]:
            expected[left] = (99-points[right][0], points[right][1])
            expected[right] = (99-points[left][0], points[left][1])
        self.assertEqual(unmirror_pose(points, 100), expected)
        self.assertEqual(unmirror_pose(expected, 100), points)
        self.assertEqual(unmirror_pose({9:(0,3)}, 100), {10:(99,3)})
        self.assertEqual(points[9], (19,29))

    def test_collapsed_pose_has_no_geometric_evidence(self):
        points = dict.fromkeys(range(5, 17), (20, 20))
        self.assertFalse(mirror_agreement(points, points))
