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
        from unittest.mock import patch
        probe = patch('studio_review.verify_video_timing')
        self.probe = probe.start()
        self.addCleanup(probe.stop)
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

    def test_optional_processing_rate(self):
        for invalid in [True, -1, 0, float('nan'), float('inf')]:
            with self.assertRaises(ValueError):
                package_review(self.video, [self.row], 640, 360, processing_fps=invalid)
        package_review(self.video, [self.row], 640, 360, processing_fps=0.61)
        data = json.loads(self.video.with_suffix('.pose.json').read_text())
        self.assertEqual((data['fps'], data['processingFps']), (12, 0.61))

    def test_reject_inconsistent_reports(self):
        for change in [dict(key='empty'), dict(i=1), dict(after=-1), dict(after=True),
                       dict(tile_matches=1, reference=2), dict(after=1, tile_matches=1, reference=0)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                package_review(self.video, [dict(self.row, **change)], 640, 360)
        with self.assertRaises(ValueError):
            package_review(self.video, [], 640, 360)

    def test_limit_counts_and_preserve_existing_review(self):
        from studio_review import MAX_FRAMES
        package_review(self.video, [self.row], 640, 360)
        dest = self.video.with_suffix('.pose.json')
        previous = dest.read_bytes()
        for rows in ([dict(self.row, after=1001)], (dict(self.row, i=i) for i in range(MAX_FRAMES+1))):
            with self.assertRaises(ValueError):
                package_review(self.video, rows, 640, 360)
            self.assertEqual(dest.read_bytes(), previous)
        with self.video.open('wb') as f:
            f.truncate(24 * 1024**2)
        with self.assertRaisesRegex(ValueError, '32 MiB'):
            package_review(self.video, [self.row], 640, 360)
        self.assertEqual(dest.read_bytes(), previous)

    def test_chunk_boundary_and_exact_encoded_limit(self):
        from unittest.mock import patch
        raw = bytes(range(251)) * 1000
        self.video.write_bytes(raw)
        package_review(self.video, [self.row], 640, 360)
        dest = self.video.with_suffix('.pose.json')
        expected = dest.read_bytes()
        self.assertEqual(base64.b64decode(json.loads(expected)['mp4'], validate=True), raw)
        with patch('studio_review.MAX_REVIEW_BYTES', len(expected)):
            package_review(self.video, [self.row], 640, 360)
        with patch('studio_review.MAX_REVIEW_BYTES', len(expected)-1), self.assertRaises(ValueError):
            package_review(self.video, [self.row], 640, 360)
        self.assertEqual(dest.read_bytes(), expected)
