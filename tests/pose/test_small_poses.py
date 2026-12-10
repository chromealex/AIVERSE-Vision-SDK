import json
from unittest import TestCase

from overlay import marker_scale
from readiness import HERE, audit
from test_readiness import sample
from tile_review import recover_small


def body(dx=0, dy=0, scale=1):
    return {i: (dx+x*scale, dy+y*scale) for i, x, y in (
        (5,20,10), (6,28,10), (11,21,24), (12,27,24),
        (13,21,33), (14,27,33), (15,21,42), (16,27,42))}


class SmallPoseTests(TestCase):
    def test_require_two_tiles_same_person_and_original_priority(self):
        p, q = body(), body(1)
        pair = [(0,.25,p), (1,.20,q)]
        self.assertEqual(recover_small([], pair, 320), [p])
        self.assertEqual(recover_small([], pair[::-1], 320), [p])
        self.assertEqual(recover_small([q], pair, 320), [q])
        for bad in [(0,.25,q), (1,.19,q), (1,.28,body(20)), (1,.28,body(scale=2))]:
            self.assertEqual(recover_small([], [pair[0], bad], 320), [])
        self.assertEqual(recover_small([], [(0,.24,p),(1,.24,q)], 320), [])

    def test_missing_ankle_and_conflicting_lower_body(self):
        p, q = body(), body(1)
        del q[15]
        self.assertEqual(recover_small([], [(0,.35,p),(1,.35,q)], 320), [])
        q = body(1)
        q[13], q[14] = (2,33), (4,33)
        self.assertEqual(recover_small([], [(0,.35,p),(1,.35,q)], 320), [])

    def test_scale_and_separate_people(self):
        self.assertEqual(marker_scale(body()), .54)
        self.assertEqual(marker_scale(body(scale=3)), 1)
        a,b = body(),body(40)
        pairs = [(idx,.3,p) for idx in (0,1) for p in (a,b)]
        self.assertEqual(recover_small([], pairs, 320), [a,b])
        self.assertEqual(recover_small([], pairs, 200), [])

    def test_mixed_modes_rejected(self):
        rows = sample()
        self.assertFalse(audit(rows.values())['small_poses'])
        for r in rows.values():
            r['small_poses'] = True
        self.assertTrue(audit(rows.values())['small_poses'])
        for invalid in [False, 'true', 1]:
            rows['dock-1',3]['small_poses'] = invalid
            with self.assertRaises(ValueError):
                audit(rows.values())

    def test_new_stills_are_separate_from_census(self):
        data = json.loads((HERE/'wide-review.json').read_text())
        self.assertEqual({(r['clip'],r['second']) for r in data},
                         {(k,t) for k in ('dock-1','dock-2') for t in (3,18)})
        self.assertEqual(len(data),4)
        self.assertEqual(sum(len(r['people']) for r in data),16)
        for row in data:
            for x,y,r,b in row['people'] + row['uncertain']:
                self.assertTrue(0 <= x < r < 1280 and 0 <= y < b < 720)
