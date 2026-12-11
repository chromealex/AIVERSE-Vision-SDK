from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from readiness import LENGTHS
from render_comparison import compare_videos, frame_hashes


class RenderTests(TestCase):
    def test_equal_counts_can_hide_a_moved_overlay(self):
        def hashes(path, key):
            values = ['a']*LENGTHS[key]
            if path.parent.name == 'after' and key == 'shop':
                values[3] = 'b'
            return values
        before = {(key, i): {'after': 1} for key, n in LENGTHS.items() for i in range(n)}
        after = dict(before)
        after['shop', 3] = {'after': 1, 'badges': [[0, 0, 10, 10]]}
        with patch('render_comparison.frame_hashes', side_effect=hashes):
            result = compare_videos(Path('before'), Path('after'), before, after)
        self.assertEqual(result['frames'], 157)
        self.assertFalse(result['identicalPixels'])
        self.assertEqual(result['changedFrames'], 1)
        self.assertEqual(result['clips']['shop']['changedDespiteEqualCount'], [3])
        self.assertEqual(result['clips']['shop']['changedBadgeRecordsAt'], [3])

    def test_rejects_bad_geometry_timing_hash_and_partial_video(self):
        lines = ['#tb 0: 1/120000', '#dimensions 0: 720x1280']
        lines += [f'0,{i*10000},{i*10000},10000,2764800,'+'a'*64 for i in range(18)]
        with patch('render_comparison.subprocess.check_output') as ffmpeg:
            ffmpeg.return_value = '\n'.join(lines)
            self.assertEqual(frame_hashes(Path('empty.mp4'), 'empty'), ['a'*64]*18)
            for bad in [lines[:-1], lines+[lines[-1]], lines[:1]+lines[2:],
                        lines[:2]+[lines[3]]+lines[3:], lines[:-1]+[lines[-1][:-1]],
                        lines[:-1]+[lines[-1].replace(',10000,', ',5000,')]]:
                ffmpeg.return_value = '\n'.join(bad)
                with self.assertRaises(ValueError):
                    frame_hashes(Path('empty.mp4'), 'empty')
