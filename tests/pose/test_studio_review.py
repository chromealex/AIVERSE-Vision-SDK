import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from studio_review import package_review


class StudioReviewTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.video = Path(tmp.name) / 'shop.mp4'
        self.video.write_bytes(b'local clip')
        self.row = dict(key='shop', i=0, after=0, path='/private/input', coords=[1, 2])

    def test_round_trip_and_privacy(self):
        package_review(self.video, [self.row, dict(self.row, i=1, reference=0, tile_matches=0)], 640, 360)
        data = json.loads(self.video.with_suffix('.pose.json').read_text())
        self.assertEqual(set(data), {'format', 'clip', 'fps', 'width', 'height', 'frames', 'sha256', 'mp4'})
        self.assertEqual(data['clip'], 'shop')
        self.assertEqual(data['frames'], [[0], [0, 0, 0]])
        self.assertEqual(base64.b64decode(data['mp4']), self.video.read_bytes())
        self.assertEqual(data['sha256'], hashlib.sha256(self.video.read_bytes()).hexdigest())

    def test_candidate_counts_are_optional_but_complete(self):
        rows = [dict(self.row, after=1, candidates=2), dict(self.row, i=1, candidates=0)]
        package_review(self.video, rows, 640, 360)
        report = json.loads(self.video.with_suffix('.pose.json').read_text())
        self.assertEqual(report['candidateCounts'], [2, 0])
        for invalid in [0, None, False, 1001]:
            with self.assertRaises(ValueError):
                package_review(self.video, [dict(rows[0], candidates=invalid)], 640, 360)

    def test_custom_clip_and_fractional_rate(self):
        clip = self.video.with_name('aisle.mp4')
        clip.write_bytes(self.video.read_bytes())
        row = dict(self.row, key='aisle')
        package_review(clip, [row], 640, 360, fps=12.5)
        report = json.loads(clip.with_suffix('.pose.json').read_text())
        self.assertEqual((report['clip'], report['fps']), ('aisle', 12.5))
        for invalid in [True, 0, -1, float('nan'), float('inf')]:
            with self.assertRaises(ValueError):
                package_review(clip, [row], 640, 360, fps=invalid)

    def test_reject_inconsistent_reports(self):
        for change in [dict(key='empty'), dict(i=1), dict(after=-1), dict(after=True),
                       dict(tile_matches=1, reference=2), dict(after=1, tile_matches=1, reference=0)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                package_review(self.video, [dict(self.row, **change)], 640, 360)
        with self.assertRaises(ValueError):
            package_review(self.video, [], 640, 360)
