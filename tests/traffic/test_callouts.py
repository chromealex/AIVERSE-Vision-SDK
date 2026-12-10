import math
import unittest
from callouts import inspect_frame, cuts, crosses
from review import rail, review


class CivilTrafficTests(unittest.TestCase):
    def test_geometry_across_vehicle_sizes(self):
        for kind, width in [('car', 28), ('truck', 126), ('bus', 207), ('train', 840)]:
            with self.subTest(kind=kind):
                b = (200, 200, 200+width, 278)
                r = inspect_frame([b], {0: (200+width/2, 158)})
                self.assertEqual(r.pop('boxes'), 1)
                self.assertEqual(r.pop('captions'), 1)
                self.assertFalse(any(r.values()))

    def test_crossed_pair_counted_once(self):
        r = inspect_frame([(80, 260, 120, 310), (480, 260, 520, 310)],
                          {0: (500, 60), 1: (100, 60)})
        self.assertEqual(r['crossingLeaders'], 1)
        self.assertFalse(crosses(((1, 0), (1, 1)), ((1, 1), (2, 2))))

    def test_leader_through_another_box(self):
        r = inspect_frame([(100, 300, 180, 400), (120, 180, 160, 200)], {0: (140, 50)})
        self.assertEqual(r['leaderOnOtherBox'], 1)
        self.assertEqual(r['badgeOnBox'], 0)
        self.assertTrue(cuts(((0, 0), (30, 0)), (5, 0, 10, 4)))
        self.assertFalse(cuts(((0, 0), (4, 0)), (5, 0, 10, 4)))

    def test_badges_and_bounds(self):
        r = inspect_frame([(0, 0, 44, 44), (300, 400, 460, 450)],
                          {0: (30, 30), 1: (60, 30)})
        self.assertEqual(r['outside'], 1)
        self.assertEqual(r['badgeOnBadge'], 1)
        self.assertEqual(r['badgeOnBox'], 2)
        self.assertGreater(r['leaderOnBadge'], 0)

    def test_bad_data_and_dropped_detections(self):
        for box in [(0, 0, 0, 12), (0, 0, math.nan, 7), (0, 0, 1281, 1)]:
            with self.assertRaises(ValueError):
                inspect_frame([box], {})
        with self.assertRaises(ValueError):
            inspect_frame([], {0: (15, 33)})
        with self.assertRaises(ValueError):
            review([dict(boxes=[], captions={}, width=1280, height=720, inputCount=1)])
        self.assertEqual(inspect_frame([], {})['captions'], 0)

    def test_passenger_train_counts(self):
        r = rail({'raw': [1, 2, 2, 0], 'displayed': [1, 1, 2, 0]})
        self.assertEqual(r['extraCaptionFrames'], [2])
        self.assertEqual(r['missing'], 1)
        for shown in ([2], [1, 1], [-1], [True]):
            with self.assertRaises(ValueError):
                rail({'raw': [1], 'displayed': shown})

    def test_quality_gate_detects_hidden_badges_and_crossings(self):
        from regression import BASE, failures
        report = {name: dict(frames=f, totals=dict(boxes=b, captions=c, outside=0,
                  badgeOnBadge=0, badgeOnBox=0, crossingLeaders=0, leaderOnBadge=0,
                  leaderOnOtherBox=0)) for name, (f, b, c, *_) in BASE.items()}
        report['passengerTrain'] = dict(frames=144, missing=0, shownMultiple=0)
        self.assertEqual(list(failures(report)), [])
        report['E18']['totals']['captions'] -= 1
        report['A40']['totals']['crossingLeaders'] = 2
        report['passengerTrain']['missing'] = 1
        self.assertEqual(len(list(failures(report))), 3)
