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
