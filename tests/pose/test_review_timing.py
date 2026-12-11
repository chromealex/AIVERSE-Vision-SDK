import json
from pathlib import Path
import tempfile
import unittest
import subprocess

from studio_review import package_review


class ReviewTimingTest(unittest.TestCase):
    def test_fractional_rate_and_uneven_intermediate_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / 'aisle.mp4'
            rows = [dict(key='aisle', i=i, after=0) for i in range(4)]
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            'color=size=64x48:rate=25/2', '-frames:v', '4',
                            '-c:v', 'libx264', '-bf', '0', str(video)], check=True)
            package_review(video, rows, 64, 48, fps=12.5)
            review = video.with_suffix('.pose.json')
            before = review.read_bytes()
            self.assertEqual(len(json.loads(before)['frames']), 4)
            # Shift only the second sample by one source tick inside a 12.5 fps clip.
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            'color=size=64x48:rate=25/2', '-frames:v', '4',
                            '-vf', "settb=1/25,setpts='PTS+eq(N,1)'", '-enc_time_base', '1/25',
                            '-fps_mode', 'vfr', '-c:v', 'libx264', '-bf', '0', str(video)], check=True)
            info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries',
                              'stream=duration,nb_frames', '-of', 'json', str(video)]))['streams'][0]
            self.assertEqual(int(info['nb_frames']), 4)
            self.assertAlmostEqual(float(info['duration']), 4/12.5)
            with self.assertRaisesRegex(ValueError, 'timestamps'):
                package_review(video, rows, 64, 48, fps=12.5)
            self.assertEqual(review.read_bytes(), before)

    def test_skeleton_only_rejects_mixed_rows_and_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / 'shop.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=s=64x48:r=12',
                            '-f', 'lavfi', '-i', 'anullsrc', '-t', '1', '-c:v', 'libx264',
                            '-c:a', 'aac', str(video)], check=True)
            rows = [dict(key='shop', i=i, after=0, skeleton_only=True) for i in range(12)]
            with self.assertRaisesRegex(ValueError, 'single video track'):
                package_review(video, rows, 64, 48)
            del rows[-1]['skeleton_only']
            with self.assertRaisesRegex(ValueError, 'Mixed skeleton-only'):
                package_review(video, rows, 64, 48)
            self.assertFalse(video.with_suffix('.pose.json').exists())
