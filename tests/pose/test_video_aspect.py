"""Decode the same display geometry from square and anamorphic source pixels."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from process_video import decode_command


class VideoAspectTest(unittest.TestCase):
    def test_letterbox_and_pillarbox_in_display_coordinates(self):
        with TemporaryDirectory() as tmp:
            for sar, expected in [('1/1', (80, 0, 560, 480)),
                                  ('2/1', (0, 80, 640, 400)),
                                  ('1/2', (200, 0, 440, 480))]:
                with self.subTest(sar=sar):
                    source = Path(tmp) / 'source.mkv'
                    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'lavfi',
                                    '-i', 'color=white:size=120x120:rate=12', '-vf', 'setsar=' + sar,
                                    '-frames:v', '3', '-c:v', 'ffv1', str(source)], check=True)
                    raw = subprocess.check_output(decode_command(source, 640, 480, 12))
                    frames = np.frombuffer(raw, np.uint8).reshape(3, 480, 640, 3)
                    for frame in frames:
                        y, x = np.where(frame[:, :, 0] > 127)
                        self.assertEqual((x.min(), y.min(), x.max()+1, y.max()+1), expected)
