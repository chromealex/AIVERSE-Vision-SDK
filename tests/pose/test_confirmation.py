from unittest import TestCase

from readiness import audit
from test_readiness import sample
from test_small_poses import body
from tile_review import confirm_nearby, confirmed_frames


class ConfirmationTests(TestCase):
    def test_confidence_and_missing_joints(self):
        p = body()
        del p[15]
        for score, sides, expected in [(.4, 1, [p]), (.39, 1, []), (.2, 2, [p]), (.19, 2, [])]:
            actual = confirm_nearby([], [(0, score, p)], [body(1)], [body(-1)] if sides == 2 else [])
            self.assertEqual(actual, expected)
        self.assertEqual(confirm_nearby([], [], [body()], [body()]), [])
        self.assertEqual(confirm_nearby([], [(0, .9, p)], [body(60)], [body(60)]), [])

    def test_ambiguity_existing_poses_and_fragments(self):
        candidates = [(0, .5, body()), (1, .6, body(1))]
        self.assertEqual(confirm_nearby([], candidates, [body(), body(1)], []), [])
        self.assertEqual(confirm_nearby([], candidates, [], [body()]), [body(1)])
        self.assertEqual(confirm_nearby([body(2)], candidates, [body()], []), [body(2)])
        self.assertEqual(confirm_nearby([body(scale=3)], [(0,.6,body(40,40))], [body(40,40)], []), [body(scale=3)])

    def test_no_propagation_or_cross_clip_state(self):
        def frame(i, accepted):
            return None, [], None, dict(i=i, total_ms=1), [(0,.5,body())], accepted
        stream = [frame(0,[body()]), frame(1,[]), frame(2,[])]
        self.assertEqual([r[3]['confirmed'] for r in confirmed_frames(stream)], [0,1,0])
        self.assertEqual([r[3]['confirmed'] for r in confirmed_frames(stream[::-1])], [0,1,0])
        self.assertEqual(list(confirmed_frames([])), [])
        self.assertEqual(list(confirmed_frames([frame(0,[])]))[0][-1], [])

    def test_audit_rejects_mixed_modes_and_impossible_counts(self):
        rows = sample()
        for row in rows.values():
            row.update(small_poses=True, confirmed=0)
        self.assertTrue(audit(rows.values())['confirm_nearby'])
        for bad in (-1, 1, False, 0.1):
            rows['empty',0]['confirmed'] = bad
            with self.assertRaises(ValueError):
                audit(rows.values())
        del rows['empty',0]['confirmed']
        with self.assertRaises(ValueError):
            audit(rows.values())

    def test_tile_candidates_reach_confirmation_without_automatic_acceptance(self):
        from unittest.mock import patch
        from PIL import Image
        import tile_review as model
        proposals = []
        frame = Image.new('RGB', (1280,720))
        def batch(parts, pool):
            return [[(.3, body(), [])]] + [[] for _ in parts[1:]]
        with patch.object(model, 'batch_estimate', batch):
            accepted, _ = model.expanded(frame, [], .25, small_poses=True, proposals=proposals)
        self.assertEqual(accepted, [])
        self.assertEqual(proposals, [((0,0), .3, body())])
        self.assertEqual(confirm_nearby(accepted, proposals, [body()], [body()]), [body()])
