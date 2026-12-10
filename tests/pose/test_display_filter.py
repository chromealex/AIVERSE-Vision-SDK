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

class NearbyCaptionTests(TestCase):
    def test_separated_and_inside_picture(self):
        from nearby import place, WIDTH, HEIGHT
        previous=[]
        for shift in range(0,40,2):
            bodies=[{j:(x+shift,y+240) for j,(x,y) in pose(dx).items()}
                    for dx in (0,65,112,610)]
            result=place(bodies,720,1280,previous)
            self.assertEqual(len(result),4)
            for i,(x,y,a,b) in enumerate(result):
                self.assertTrue(0<=a<=720-WIDTH and 0<=b<=1280-HEIGHT)
                for _,_,u,v in result[:i]:
                    self.assertTrue(abs(u-a)>=WIDTH or abs(v-b)>=HEIGHT)
        self.assertEqual(place([],720,1280,previous),[])
        self.assertEqual(previous,[])

    def test_label_follows_motion_and_ignores_jitter(self):
        from nearby import place, anchor
        from math import dist
        state=[]
        def at(dx):
            return place([{j:(x,y+300) for j,(x,y) in pose(dx).items()}],1280,720,state)[0]
        start=at(300)
        self.assertEqual(start[2:],at(301)[2:])
        for dx in range(302,650,5):
            x,y,a,b=at(dx)
            self.assertLess(dist((x,y),anchor(x,y,a,b)),110)
        self.assertGreater(a-start[2],300)

    def test_limit_diagonal_caption_steps(self):
        from nearby import place
        from math import dist
        state=[]
        for offset in (0, 12, 0, 12, 0):
            old = state.copy()
            point = {j:(x,y+300+offset) for j,(x,y) in pose(300+offset).items()}
            current = place([point],1280,720,state)[0]
            if old:
                self.assertLessEqual(dist(old[0][2:],current[2:]),8)

    def test_local_motion_does_not_hide_slot_changes_or_bridge_gaps(self):
        from overlay_audit import local_motion
        stats = local_motion([[(50,100,10,20)], [(55,100,20,20)],
                              [(155,100,120,20)], [], [(155,100,130,20)]])
        self.assertEqual(stats['localPairs'],1)
        self.assertEqual(stats['localJumps'],1)
        self.assertEqual(stats['distantPairs'],1)
        self.assertEqual(stats['distantJumps'],1)
        self.assertEqual(stats['labels'],4)
        self.assertEqual(stats['meanLeaderPx'],43)
        self.assertIsNone(local_motion([[],[]])['maxLeaderPx'])
