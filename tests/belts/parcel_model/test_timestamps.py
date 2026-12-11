import json
from unittest import TestCase
from unittest.mock import patch

from timestamps import timeline


class PresentationTimesTest(TestCase):
    def timestamps(self, container, values):
        doc = dict(format=dict(format_name=container),
                   frames=[dict(best_effort_timestamp_time=t) for t in values])
        with patch('timestamps.subprocess.check_output', return_value=json.dumps(doc).encode()):
            return timeline('clip')

    def test_mp4_delayed_video_and_variable_spacing(self):
        times = ['0.400000','0.433333','0.500000']
        self.assertEqual(self.timestamps('mov,mp4,m4a,3gp,3g2,mj2', times), [400000,433333,500000])
        self.assertEqual(self.timestamps('matroska,webm', times), [0,33333,100000])

    def test_negative_start_and_duplicate_frames(self):
        self.assertEqual(self.timestamps('mov,mp4', ['-0.002000','0.020000']), [0,22000])
        with self.assertRaises(ValueError):
            self.timestamps('mov,mp4', ['0.000000','0.000000'])
