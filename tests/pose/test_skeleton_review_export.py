"""The fixed-scene skeleton export must not copy source pixels into either view."""
import io
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import tile_review
from tile_report import generate


class SkeletonReviewExportTest(unittest.TestCase):
    def test_report_does_not_copy_source_video_into_skeleton_review(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'frames.jsonl').write_text('{}\n')
            with patch('tile_report.audit_folder', return_value=([{'skeleton_only': True}], {})):
                with self.assertRaisesRegex(ValueError, 'skeleton-only reference'):
                    generate(root/'new', root)
            self.assertFalse((root/'new/original').exists())

    def test_video_and_annotated_preview_are_independent_of_source_color(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = root / 'Runtime'
            runtime.mkdir()
            pose = {5:(110, 150), 7:(112, 165), 9:(125, 172), 11:(115, 180)}
            outputs = []
            with (patch.object(tile_review, 'root', root),
                  patch.object(tile_review, 'joints', [], create=True),
                  patch.object(tile_review, 'refs', {'dock-1':{'0':[[90, 120, 150, 210]]}}, create=True),
                  patch.object(tile_review, 'infer', return_value=([], [pose]), create=True),
                  patch.object(tile_review, 'expanded', return_value=([pose], 0))):
                for color in ('red', 'green'):
                    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                                    f'color={color}:s=1280x720:r=12', '-frames:v', '2',
                                    str(runtime / 'dock-1.mp4')], check=True)
                    dest = root/color
                    dest.mkdir()
                    log = io.StringIO()
                    tile_review.run('dock-1', dest, log, steady=True, skeleton_only=True)
                    self.assertTrue(all(json.loads(line)['skeleton_only'] for line in log.getvalue().splitlines()))
                    outputs.append([(dest/name).read_bytes() for name in ('dock-1.mp4', 'dock-1-0.jpg')])
            self.assertEqual(outputs[0], outputs[1])
