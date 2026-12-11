from unittest import TestCase

from captions import Captions
from test_small_poses import body


class CaptionTests(TestCase):
    def test_arrival_on_left_does_not_renumber_visible_labels(self):
        c = Captions()
        self.assertEqual(c.assign([body(60),body(120)]), [1,2])
        self.assertEqual(c.assign([body(),body(61),body(121)]), [3,1,2])
        self.assertEqual(c.assign([body(62),body(122)]), [1,2])
        self.assertEqual(c.assign([body(123),body(63),body()]), [2,1,3])

    def test_crossing_and_order_change(self):
        c = Captions()
        for x in (0,10,20):
            self.assertEqual(c.assign([body(x),body(50-x)]),[1,2])
        for x in (30,40,50):
            self.assertEqual(c.assign([body(50-x),body(x)]),[2,1])

    def test_gaps_expiry_and_clip_reset(self):
        c = Captions()
        self.assertEqual(c.assign([body()]),[1])
        for _ in range(5):
            self.assertEqual(c.assign([]),[])
        self.assertEqual(c.assign([body(2)]),[1])
        for _ in range(6):
            c.assign([])
        self.assertEqual(c.labels,{})
        self.assertEqual(c.assign([body(2)]),[2])
        self.assertEqual(Captions().assign([body(2)]),[1])

    def test_no_double_assignment_and_no_long_jump(self):
        c = Captions()
        c.assign([body()])
        self.assertEqual(c.assign([body(2),body(5)]),[1,2])
        self.assertEqual(c.assign([body(300)]),[3])

    def test_layout_stays_with_its_badge(self):
        c = Captions()
        layout = []
        poses = [body(180,240),body(450,240)]
        c.assign(poses)
        c.place(poses,800,540,layout)
        original = list(layout)
        c.assign(poses[::-1])
        c.place(poses[::-1],800,540,layout)
        self.assertEqual(layout,original[::-1])

    def test_dense_frame_keeps_a_badge_for_every_pose(self):
        from nearby import HEIGHT, WIDTH, place

        poses = [{5: (35+x, 40+y), 6: (47+x, 40+y), 11: (38+x, 66+y)}
                 for y in range(0, 350, 70) for x in range(0, 576, 72)]
        layout = []
        for frame in (poses, poses[::-1], [], poses[:2]):
            place(frame, 640, 480, layout)
            self.assertEqual(len(layout), len(frame))
            for _, _, x, y in layout:
                self.assertTrue(0 <= x <= 640-WIDTH and 0 <= y <= 480-HEIGHT)
