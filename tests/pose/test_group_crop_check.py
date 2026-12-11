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

    def test_scale_check_maps_right_crop_and_requires_matching_joints(self):
        # Encode x origin in the first pixel of each crop.
        for x in (0, 50, 100):
            self.frame.putpixel((x, 0), (x, 0, 0))
        def infer(image, **kwargs):
            if image.width == 300:
                return ([],)
            origin = image.getpixel((0, 0))[0]
            x = 15 if not origin else 160 - origin
            pose = {5:(x, 10), 6:(x+3, 10), 11:(x, 40), 12:(x+3, 40)}
            if image.width == 250 and not origin:
                del pose[12]
            return ([pose],)
        poses = with_side_views(self.frame, infer, True, scale_check=True)
        self.assertEqual(len(poses), 1)
        self.assertEqual(poses[0][5], (160, 10))
