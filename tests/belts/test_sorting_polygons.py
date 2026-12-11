import copy
import json
from pathlib import Path
import runpy
import tempfile
import unittest

HERE = Path(__file__).parent
split = runpy.run_path(str(HERE/'sorting-split.py'))
inputs = split['polygon_inputs']
manifest = json.loads((HERE/'sorting-polygons.json').read_text())


class SortingPolygons(unittest.TestCase):
    def test_fixed_recordings_and_derived_boxes(self):
        clips, polygons = inputs(HERE, manifest)
        self.assertEqual(len(polygons), 16)
        self.assertEqual(sum(map(len, polygons)), 70)
        self.assertEqual([len(c['frames']) for _, c in clips], [8, 8])
        self.assertEqual(len({c['sha256'] for _, c in clips}), 2)
        self.assertEqual(split['visible_bounds']([0, 5, 12, 4, 10, 13]), [0, 4, 12, 9])

    def test_invalid_outline(self):
        for points in ([], [0, 0, 1, 1, 2, 2], [1, 2, 3, 4, 5, 6, 7],
                       [0, 0, 1, 1, 305, 0], [1, 3, 2, 4, float('nan'), 2]):
            with self.assertRaises(ValueError):
                split['visible_bounds'](points)

    def test_missing_frame_or_swapped_recording(self):
        data = copy.deepcopy(manifest)
        data['clips'].reverse()
        with self.assertRaises(ValueError):
            inputs(HERE, data)
        data['clips'].reverse()
        data['clips'][0]['frames'].popitem()
        with self.assertRaises(ValueError):
            inputs(HERE, data)

    def test_wrong_hash_cannot_create_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'file-004.mp4').write_bytes(b'wrong input')
            with self.assertRaisesRegex(ValueError, 'Unexpected recording'):
                split['decode'](root, root/'out', outlines=True)
            self.assertFalse((root/'out').exists())
