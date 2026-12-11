import io
import unittest

from process_video import decoded_images, fit_joints


class ReviewGeometryTests(unittest.TestCase):
    def test_decode_uses_dimensions_of_each_frame(self):
        frames = b'P6\n2 1\n255\n' + bytes(range(6)) + b'P6\n1 2\n255\n' + bytes(range(6,12))
        first, second = decoded_images(io.BytesIO(frames))
        self.assertEqual(((2,1),(1,2)), (first.size,second.size))
        self.assertEqual(second.getpixel((0,1)), (9,10,11))
        with self.assertRaises(ValueError):
            list(decoded_images(io.BytesIO(frames[:-1])))

    def test_pose_coordinates_follow_picture_when_composing_the_review(self):
        pose = {5:(0,0), 9:(180,320)}
        self.assertEqual(fit_joints([pose], (360,640), (640,480)), [{5:(185,0), 9:(320,240)}])
        self.assertEqual(fit_joints([pose], (640,480), (640,480)), [pose])
