"""Exercise the skeleton-only packaging contract through the custom-video exporter."""
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import process_video
from studio_review import package_review


class CustomReviewExportTest(unittest.TestCase):
    def test_unexpected_audio_keeps_previous_review(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'source.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                            'color=s=64x48:r=12', '-frames:v', '2', str(source)], check=True)
            digests = {}
            for name in ('rtm.zip', 'rtmo.zip'):
                (root / name).write_bytes(b'test archive')
                digests['Runtime/' + name] = hashlib.sha256(b'test archive').hexdigest()
            (root / 'assets.json').write_text(json.dumps(digests))
            output = root / 'result.pose.json'
            output.write_bytes(b'previous review')

            def attach_track(video, *args, **kwargs):
                corrupted = video.with_name('extra-track.mp4')
                subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-f', 'lavfi',
                                '-i', 'anullsrc', '-c:v', 'copy', '-c:a', 'aac',
                                '-shortest', str(corrupted)], check=True)
                corrupted.replace(video)
                return package_review(video, *args, **kwargs)

            with (patch.object(process_video, '__file__', str(root / 'process_video.py')),
                  patch.object(process_video, 'load', return_value=lambda *a, **k: ([], [])),
                  patch.object(process_video, 'package_review', side_effect=attach_track)):
                with self.assertRaisesRegex(ValueError, 'single video track'):
                    process_video.process(source, root, output)
            self.assertEqual(output.read_bytes(), b'previous review')
