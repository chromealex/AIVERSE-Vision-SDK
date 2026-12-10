from unittest import TestCase

from display_filter import Stability, display_window, smooth
from overlay import badge_slots
from overlay_audit import movements


def pose(dx):
    return {5:(10+dx,10),6:(30+dx,10),11:(10+dx,70),12:(30+dx,70)}


class DisplayFilterTests(TestCase):
    def test_motion_and_missing_frames(self):
        frames = [(0,[pose(20),pose(0)]),(1,[]),(2,[pose(5)])]
        result = list(display_window(frames))
        self.assertEqual([frame[0] for frame,*_ in result], [0,1,2])
        self.assertEqual(result[0][2], [pose(0),pose(20)])
        self.assertEqual(smooth(*result[1][1:]), [])
        self.assertEqual(smooth([pose(0)], [pose(3)], [pose(6)]), [pose(3)])
        self.assertEqual(smooth([pose(0)], [pose(4)], [pose(96)]), [pose(4)])
        self.assertEqual(smooth([pose(0)], [pose(4)], []), [pose(4)])

    def test_jitter_is_reduced_without_adding_a_joint(self):
        current = pose(4)
        del current[11]
        shown = smooth([pose(0)], [current], [pose(0)])
        self.assertEqual(shown[0], {5:(12,10),6:(32,10),12:(32,70)})
        self.assertEqual(current[5], (14,10))
        metrics = Stability()
        for before, after in [([pose(0)],[pose(0)]), ([current], shown), ([pose(0)],[pose(0)])]:
            metrics.add(before,after)
        self.assertEqual(metrics.summary()['samples'], 3)
        self.assertEqual(metrics.summary()['rawDeviationPx'], 4)
        self.assertEqual(metrics.summary()['displayedDeviationPx'], 2)

    def test_stationary_slots_and_transition_counts(self):
        for size in [(720,1280),(1280,720),(854,480)]:
            full = badge_slots(*size,4)
            self.assertTrue(all(x+w < other[0] for (x,y,w),other in zip(full,full[1:])))
            for n in range(5):
                self.assertEqual(badge_slots(*size,n), full[:n])
        stats=movements([[(10,30),(150,30)],[(11,30)],[],[(90,30)],[(110,30)]])
        self.assertEqual(stats['pairs'],2)
        self.assertEqual(stats['countChanges'],3)
        self.assertEqual(stats['jumpsOver8Px'],1)
        self.assertIsNone(movements([[],[]])['meanPx'])
