import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from PIL import Image

from backend import load, prepare
from readiness import audit, audit_folder, LENGTHS
from test_readiness import sample


class AccelerationTests(TestCase):
    def test_planar_input_matches_legacy_layout(self):
        for width, height in ((320, 320), (720, 1280), (854, 480), (1280, 720)):
            rng = np.random.default_rng(width)
            im = Image.fromarray(rng.integers(256, size=(height, width, 3), dtype=np.uint8))
            for mirror in (False, True):
                source = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if mirror else im
                scale = 640 / max(width, height)
                resized = source.resize((round(width*scale), round(height*scale)),
                                        Image.Resampling.BILINEAR)
                ref = np.full((640, 640, 3), 114, dtype=np.float32)
                ref[:resized.height, :resized.width] = np.asarray(resized)[:, :, ::-1]
                actual = prepare(im, mirror)
                self.assertTrue(actual.flags.c_contiguous)
                np.testing.assert_array_equal(actual, ref.transpose(2, 0, 1)[None])

    def test_unavailable_hardware_fails_before_reading_weights(self):
        with patch('backend.rt.get_available_providers', return_value=['CPUExecutionProvider']):
            with self.assertRaisesRegex(RuntimeError, 'unavailable'):
                load(Path('unused'), coreml=True)

    def test_mixed_and_unknown_providers_fail(self):
        for name in ('coreml', 'unsupported'):
            rows = sample()
            rows['shop', 1]['provider'] = name
            with self.assertRaises(ValueError):
                audit(rows.values())

    def test_export_timing(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            rows = sample()
            (path/'frames.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows.values()))
            _, legacy = audit_folder(path)
            self.assertEqual(legacy['provider'], 'cpu')
            self.assertNotIn('exportFps', legacy['total'])
            times = dict(startup=1., wall=16.7, clips={k: n/10 for k,n in LENGTHS.items()})
            (path/'timing.json').write_text(json.dumps(times))
            _, result = audit_folder(path)
            self.assertAlmostEqual(result['total']['exportFps'], 157/16.7)
            self.assertAlmostEqual(result['clips']['shop']['exportFps'], 10.)
            times['clips']['shop'] = .01
            (path/'timing.json').write_text(json.dumps(times))
            with self.assertRaises(ValueError):
                audit_folder(path)

    def test_parallel_mode_must_be_consistent_and_coreml(self):
        for mixed, value in ((False, True), (True, True), (True, 1)):
            rows = sample()
            if mixed:
                for row in rows.values():
                    row['provider'] = 'coreml'
            rows['shop', 1]['parallel_tiles'] = value
            with self.assertRaisesRegex(ValueError, 'parallel tile'):
                audit(rows.values())

    def test_parallel_results_follow_input_order(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        import tile_review as model
        ready = Event()
        pose = {5:(28,25),6:(38,25),7:(22,37),11:(29,50),12:(37,50)}
        def estimate(index):
            if index == 0:
                self.assertTrue(ready.wait(3))
            else:
                ready.set()
            return [(.8, pose, [])]
        parts = [(0,0,0), (100,0,1)]
        with ThreadPoolExecutor(max_workers=2) as pool, \
             patch.object(model, 'candidate_tiles', return_value=parts), \
             patch.object(model, 'estimate', create=True, side_effect=estimate), \
             patch.object(model, 'supported', create=True, return_value=True):
            result, _ = model.expanded(Image.new('RGB',(320,320)), [], .4, pool, parallel_tiles=True)
        self.assertEqual(result, [pose, {j:(x+100,y) for j,(x,y) in pose.items()}])

    def test_local_overlay_matches_full_canvas(self):
        from PIL import ImageChops
        import overlay
        layouts = [[], []]
        for x,y in [(0,0), (300,180), (625,345), (None,None)]:
            poses = [] if x is None else [{5:(x,y),6:(x+12,y),11:(x+3,y+14)}]
            a = Image.new('RGB', (640,360), (90,110,132))
            b = a.copy()
            overlay.render(a, poses, steady=True, layout=layouts[0])
            with patch.object(overlay, 'layer_bounds', return_value=(0,0,*a.size)):
                overlay.render(b, poses, steady=True, layout=layouts[1])
            self.assertEqual(*layouts)
            self.assertIsNone(ImageChops.difference(a,b).getbbox())

    def test_latency_uses_frame_costs_and_weights_by_clip_length(self):
        rows = sample()
        for row in rows.values():
            row.update(raw_ms=15, total_ms=78.33, render_ms=5)
        for i in range(4):
            rows['shop', i].update(total_ms=100)
        report = audit(iter(rows.values()))
        shop = report['clips']['shop']['latency']
        self.assertEqual(shop['p95Ms'], 105)
        self.assertEqual(shop['withinBudget'], 75)
        total = report['total']['latency']
        self.assertAlmostEqual(total['p95Ms'], 83.33)
        self.assertEqual(total['withinBudget'], 153)
        self.assertAlmostEqual(total['meanTilesMs'], (153*63.33+4*85)/157)
        self.assertEqual(total['meanFullMs'], 15)
        self.assertEqual(total['meanRenderMs'], 5)

    def test_partial_or_impossible_stage_measurements(self):
        rows = sample()
        self.assertNotIn('meanTilesMs', audit(rows.values())['total']['latency'])
        rows['shop', 0]['raw_ms'] = 1
        with self.assertRaisesRegex(ValueError, 'duration'):
            audit(rows.values())
        for row in rows.values():
            row['raw_ms'] = 1
        for invalid in [True, float('nan'), 51, 0]:
            rows['shop', 1]['raw_ms'] = invalid
            with self.assertRaisesRegex(ValueError, 'duration'):
                audit(rows.values())

    def test_split_layers_keep_global_numbering_and_colors(self):
        import overlay
        layouts = [[], []]
        for offset in (0, 3, 10):
            poses = [{5:(x,y), 6:(x+15,y), 11:(x+2,y+27), 12:(x+16,y+27)}
                     for x,y in [(10,100), (75,130), (1110-offset,510)]]
            a = Image.new('RGB', (1280,720), (90,110,132))
            b = a.copy()
            self.assertEqual(overlay.render(a, poses, steady=True, layout=layouts[0]), 3)
            groups = overlay.disjoint_layers(poses, layouts[0], *a.size)
            self.assertEqual([indices for _,indices in groups], [[0,1],[2]])
            with patch.object(overlay, 'disjoint_layers', return_value=[]):
                overlay.render(b, poses, steady=True, layout=layouts[1])
            self.assertEqual(*layouts)
            self.assertEqual(a.tobytes(), b.tobytes())

    def test_layer_union_can_reach_an_earlier_neighbor(self):
        import overlay
        bounds = [(0,0,20,20),(25,0,40,50),(5,30,35,60)]
        with patch.object(overlay, 'layer_bounds', side_effect=bounds):
            self.assertEqual(overlay.disjoint_layers([{}]*3, [None]*3, 100,100),
                             [((0,0,40,60), [0,1,2])])

    def test_batch_tiles_preserve_order_padding_and_remainder(self):
        from concurrent.futures import ThreadPoolExecutor
        from backend import tile_batches
        buffers = np.empty((2, 2, 3, 640, 640), dtype=np.float32)
        parts = [Image.new('RGB', (32, 16+i), (10+i, 30, 50)) for i in range(7)]
        expected = list(map(prepare, parts))
        calls = []
        class Session:
            def run(self, outputs, feed):
                data = feed['input']
                calls.append(data.ctypes.data)
                for image in data:
                    np.testing.assert_array_equal(image, expected.pop(0)[0])
                return data[:, 2, 0, 0].copy(), [None]*len(data)
        def decode(im, mirror, value, joints):
            self.assertFalse(mirror)
            self.assertEqual(value, im.getpixel((0,0))[0])
            return int(value)
        def single(im):
            np.testing.assert_array_equal(prepare(im), expected.pop(0))
            return im.getpixel((0,0))[0]
        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(tile_batches(parts, pool, Session(), decode, single, buffers))
        self.assertEqual(result, list(range(10,17)))
        self.assertEqual(calls, [buffers[i].ctypes.data for i in (0,1,0)])
        self.assertEqual(expected, [])

    def test_batched_mode_requires_consistent_coreml_run(self):
        for coreml, parallel, value in [(False,False,True), (True,True,True),
                                         (True,False,1), (True,False,True)]:
            rows = sample()
            for row in rows.values():
                row.update(provider='coreml' if coreml else 'cpu', parallel_tiles=parallel)
            rows['shop',1]['batch_tiles'] = value
            with self.assertRaisesRegex(ValueError, 'batch'):
                audit(rows.values())
        with self.assertRaisesRegex(ValueError, 'Core ML'):
            load(Path('unused'), include_tiles=True, batch_tiles=True)

    def test_batch_with_missing_outputs_fails(self):
        from backend import tile_batches
        from unittest.mock import Mock
        session = Mock()
        session.run.return_value = ([], [])
        buffers = np.empty((2, 1, 3, 640, 640), dtype=np.float32)
        with self.assertRaises(ValueError):
            list(tile_batches([Image.new('RGB', (20, 20))], None, session, None, None, buffers))

    def test_batch_comparison_checks_media_and_each_frame(self):
        from compare_batches import compare
        with TemporaryDirectory() as temp:
            serial, batch = [Path(temp)/name for name in ('serial', 'batch')]
            for folder in (serial, batch):
                folder.mkdir()
                rows = list(sample().values())
                for row in rows:
                    row.update(provider='coreml', batch_tiles=folder == batch)
                    if 'reference' in row or 'tiles' in row:
                        (folder / f"{row['key']}-{row['i']}.jpg").write_bytes(b'photo')
                for name in LENGTHS:
                    (folder/f'{name}.mp4').write_bytes(b'video')
                (folder/'frames.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
                (folder/'timing.json').write_text(json.dumps(dict(startup=1., wall=16.7,
                    clips={k: n/10 for k,n in LENGTHS.items()})))
            result = compare(serial, batch)
            self.assertEqual(len(result['identicalMedia']), 34)
            self.assertFalse((serial/'readiness.json').exists())
            with self.assertRaisesRegex(ValueError, 'order'):
                compare(batch, serial)
            (batch/'shop.mp4').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'shop.mp4'):
                compare(serial, batch)
            rows[0]['badges'] = [[0,0,1,1]]
            (batch/'frames.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
            with self.assertRaisesRegex(ValueError, 'Different result'):
                compare(serial, batch)
