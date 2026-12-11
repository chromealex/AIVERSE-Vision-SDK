from importlib.util import find_spec
import unittest
from unittest.mock import Mock, patch

from PIL import Image
if find_spec("ultralytics"):
    from single_pass_pose_audit import tile_supplement


@unittest.skipUnless(find_spec("ultralytics"), "optional pose audit dependencies")
class TileSupplementTests(unittest.TestCase):
    def test_overlap_duplicate_and_clipped_figure(self):
        image = Image.new('RGB', (384, 288))
        original = {i: (140 + i % 2 * 8, 30 + 4*i) for i in range(5, 17)}
        added = {i: (240 + i % 2 * 8, 30 + 4*i) for i in range(5, 17)}
        cut = {i: (97 + i % 2 * 8, 30 + 4*i) for i in range(5, 17)}

        def local(pose, left):
            return {i: (x-left, y) for i, (x, y) in pose.items()}

        origins = (0, 96, 192)
        tiles = [(x, 0, image.crop((x, 0, x+192, 192))) for x in origins]
        results = [[original], [local(p, 96) for p in (original, added, cut)], [local(added, 192)]]
        model = Mock()
        model.predict.return_value = results
        with patch('single_pass_pose_audit.candidate_tiles', return_value=tiles), \
             patch('single_pass_pose_audit.visible_poses', side_effect=lambda poses: poses):
            self.assertEqual(tile_supplement(model, image, [original], 'cpu'), [original, added])


@unittest.skipUnless(find_spec("ultralytics"), "optional pose audit dependencies")
class PoseConfirmationTests(unittest.TestCase):
    def test_one_person_mask_cannot_confirm_two_skeletons(self):
        import numpy as np
        from single_pass_pose_audit import confirmed_poses
        result, person, verifier = Mock(), Mock(), Mock()
        result.keypoints.data.tolist.return_value = [[[10, 10, .9]]*17]*2
        result.boxes.xyxy.tolist.return_value = [[0, 0, 20, 20]]*2
        result.boxes.conf.tolist.return_value = [.1, .1]
        person.boxes.xyxy.tolist.return_value = [[0, 0, 20, 20]]
        person.masks.xy = [np.array([[0, 0], [20, 0], [20, 20], [0, 20]], dtype=np.float32)]
        verifier.names = {3: "person"}
        verifier.predict.return_value = [person]
        self.assertEqual(len(confirmed_poses(None, result, verifier, 1280, 'cpu')), 1)
        result.boxes.conf.tolist.return_value = [.8, .1]
        self.assertEqual(len(confirmed_poses(None, result, verifier, 1280, 'cpu')), 1)
        person.masks.xy[0] /= 4
        result.boxes.conf.tolist.return_value = [.1, .1]
        self.assertEqual(confirmed_poses(None, result, verifier, 1280, 'cpu'), [])
