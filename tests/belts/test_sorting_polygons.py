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

    def test_replay_is_disjoint_and_uses_same_checked_sources(self):
        replay = json.loads((HERE/'sorting-replay.json').read_text())
        clips, polygons = inputs(HERE, replay, replay=True)
        self.assertEqual((len(polygons), sum(map(len, polygons))), (8, 31))
        for (_, clip), old in zip(clips, manifest['clips'], strict=True):
            self.assertEqual(clip['sha256'], old['sha256'])
            self.assertTrue(set(clip['frames']).isdisjoint(old['frames']))
        with self.assertRaises(ValueError):
            inputs(HERE, manifest, replay=True)
        with self.assertRaises(ValueError):
            inputs(HERE, replay)

    def test_group_sample_is_disjoint_and_uses_verified_clips(self):
        new = json.loads((HERE/'sorting-groups.json').read_text())
        replay = json.loads((HERE/'sorting-replay.json').read_text())
        clips, polygons = inputs(HERE, new, groups=True)
        self.assertEqual((len(polygons), sum(map(len, polygons))), (6, 22))
        for (_, c), a, b in zip(clips, manifest['clips'], replay['clips'], strict=True):
            self.assertEqual(c['sha256'], a['sha256'])
            self.assertTrue(set(c['frames']).isdisjoint(set(a['frames']) | set(b['frames'])))
        with self.assertRaises(ValueError):
            inputs(HERE, new, replay=True)

    def test_early_sample_is_disjoint_and_uses_same_source_pixels(self):
        new = json.loads((HERE/'sorting-early.json').read_text())
        clips, polygons = inputs(HERE, new, early=True)
        self.assertEqual(list(map(len, polygons)), [9, 7, 5, 4])
        for filename in ('sorting-polygons.json', 'sorting-replay.json', 'sorting-groups.json'):
            old = json.loads((HERE/filename).read_text())
            for (_, clip), prior in zip(clips, old['clips'], strict=True):
                self.assertEqual(clip['sha256'], prior['sha256'])
                self.assertTrue(set(clip['frames']).isdisjoint(prior['frames']))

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
