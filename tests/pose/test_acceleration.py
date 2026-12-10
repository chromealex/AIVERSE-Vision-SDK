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
