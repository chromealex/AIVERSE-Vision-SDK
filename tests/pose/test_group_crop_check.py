from unittest import TestCase
from PIL import Image

from group_sequence import with_side_views


class CropCheckTest(TestCase):
    def setUp(self):
        self.frame = Image.new('RGB', (300, 180))

    def infer(self, frame, **kwargs):
        if frame.width == 300:
            return ([],)
        # One proposal near the left edge in each view. Only the second view
        # has an artificial left edge. Keep the two skeletons well separated.
        pose = {5: (1, 20), 6: (3, 21), 11: (4, 50), 12: (5, 51)}
        return ([pose],)

    def test_artificial_edge_only(self):
        all_poses = with_side_views(self.frame, self.infer, True)
        filtered = with_side_views(self.frame, self.infer, True, reject_edge=True)
        self.assertEqual(len(all_poses), 2)
        self.assertEqual(filtered, all_poses[:1])

    def test_verifier_receives_full_frame_and_translated_joints(self):
        seen = []
        def check(image, candidate, *, force):
            self.assertIs(image, self.frame)
            self.assertTrue(force)
            seen.append(candidate[1][5][0])
            return seen[-1] > 100
        poses = with_side_views(self.frame, self.infer, True, verify=check)
        self.assertEqual(seen, [1, 101])
        self.assertEqual(poses[0][5], (101, 20))
