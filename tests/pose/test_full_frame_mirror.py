import unittest

from backend import mirror_agreement


class MirrorAgreementTests(unittest.TestCase):
    def test_requires_corresponding_joints_across_the_body(self):
        points = {5:(10,10), 6:(30,10), 7:(8,20), 8:(34,21), 13:(9,40), 14:(29,42)}
        reflected = {j + (1 if j % 2 else -1): xy for j, xy in points.items()}
        self.assertTrue(mirror_agreement(points, reflected))
        self.assertFalse(mirror_agreement(points, points))
        self.assertFalse(mirror_agreement(points, {j:p for j,p in reflected.items() if j != 13}))

    def test_collapsed_pose_has_no_geometric_evidence(self):
        points = dict.fromkeys(range(5, 17), (20, 20))
        self.assertFalse(mirror_agreement(points, points))
