from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest import TestCase
from unittest.mock import Mock

from readiness import latency
from retail_pose import RetailPose
from test_small_poses import body
from tile_review import confirmed_frames


class GridPrefetchTests(TestCase):
    def test_overlap_preserves_order_last_frame_and_no_feedback(self):
        started = Event()
        model = RetailPose.__new__(RetailPose)
        model.grid_pool = object()

        def scan(image):
            started.set()
            return [(0.8, body())] if image != 1 else []

        model.grid_candidates = Mock(side_effect=scan)

        def frames():
            for i in range(3):
                if i == 1:
                    self.assertTrue(started.wait(2))
                yield i, [], None, dict(render_ms=1, total_ms=1), [(0, .6, body())], []

        with ThreadPoolExecutor(1) as pool:
            result = list(confirmed_frames(frames(), model, pool))
            self.assertEqual(list(confirmed_frames([], model, pool)), [])
        self.assertEqual([r[0] for r in result], [0, 1, 2])
        self.assertEqual([r[3]['grid_added'] for r in result], [1, 0, 1])
        self.assertEqual([r[3]['confirmed'] for r in result], [0, 0, 0])
        self.assertEqual(model.grid_candidates.call_count, 3)
        self.assertIn('meanGridWorkMs', latency([r[3] for r in result]))

    def test_final_scan_failure_is_not_silently_discarded(self):
        model = Mock()
        model.grid_candidates.side_effect = RuntimeError('failed scan')
        with ThreadPoolExecutor(1) as pool, self.assertRaisesRegex(RuntimeError, 'failed scan'):
            list(confirmed_frames([(None, [], None, dict(render_ms=1, total_ms=1), [], [])], model, pool))

    def test_background_work_can_overlap_but_wait_must_fit(self):
        row = dict(render_ms=1, total_ms=20, raw_ms=12, grid_added=0, grid_ms=3,
                   parallel_grid=True, grid_work_ms=30)
        self.assertEqual(latency([row])['meanGridMs'], 3)
        for changes in [dict(grid_ms=10), dict(grid_work_ms=float('nan')),
                        dict(grid_work_ms=-1), dict(parallel_grid=False)]:
            with self.assertRaises(ValueError):
                latency([row, dict(row, **changes)])
