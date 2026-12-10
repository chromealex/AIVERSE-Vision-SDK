from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase, mock, skipUnless
from importlib.util import find_spec
import json
import os

from PIL import Image
from backend import cached_model
from compare_batches import compare
from readiness import LENGTHS, audit
from retail_pose import RetailPose
from test_readiness import sample


class ParallelGridTests(TestCase):
    def test_out_of_order_tiles_keep_scan_order_and_coordinates(self):
        image = Image.new('RGB',(320,180))
        for x in range(320):
            image.putpixel((x,0),(x % 256,0,0))
        model = RetailPose.__new__(RetailPose)
        def estimate(tile):
            return [(.8,{5:(0,0),6:(79,79)})]
        model.estimate = estimate
        serial = list(model.grid_candidates(image))
        second = Event()
        def delayed(tile):
            if tile.getpixel((0,0))[0]:
                second.set()
            else:
                self.assertTrue(second.wait(2))
            return estimate(tile)
        model.estimate = delayed
        with ThreadPoolExecutor(5) as pool:
            model.grid_pool = pool
            self.assertEqual(list(model.grid_candidates(image)), serial)
        self.assertEqual(serial[-1][1][6],(319,179))

    def test_grid_comparison_requires_same_settings_and_outputs(self):
        with TemporaryDirectory() as temp:
            serial, parallel = [Path(temp)/k for k in ('serial','parallel')]
            for folder in (serial,parallel):
                folder.mkdir()
                rows = list(sample().values())
                for row in rows:
                    row.update(provider='coreml', small_poses=True, confirmed=0, grid_added=0)
                    if folder == parallel:
                        row['parallel_grid'] = True
                    if 'reference' in row:
                        row['prior_matches'] = row['tile_matches']
                    if 'reference' in row or 'tiles' in row:
                        (folder/f"{row['key']}-{row['i']}.jpg").write_bytes(b'image')
                for k in LENGTHS:
                    (folder/f'{k}.mp4').write_bytes(b'video')
                (folder/'frames.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
                (folder/'timing.json').write_text(json.dumps(dict(startup=1.,wall=16.7,
                    clips={k:n/10 for k,n in LENGTHS.items()})))
            self.assertEqual(len(compare(serial,parallel,grid=True)['identicalMedia']),34)
            with self.assertRaises(ValueError):
                compare(parallel,serial,grid=True)
            (parallel/'shop.mp4').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'Different or empty render'):
                compare(serial,parallel,grid=True)
            for value in (False,1,'true'):
                rows[0]['parallel_grid'] = value
                with self.assertRaises(ValueError):
                    audit(rows)

    @skipUnless(find_spec('onnx'), 'Optional Core ML cache dependency')
    def test_cache_keys_separate_graph_and_batch_and_leave_cpu_alone(self):
        import onnx
        data = onnx.ModelProto(producer_name='one').SerializeToString()
        providers = [('CoreMLExecutionProvider',{'ModelFormat':'MLProgram'}),'CPUExecutionProvider']
        with TemporaryDirectory() as root, mock.patch.dict(os.environ, AIVERSE_POSE_COREML_CACHE=root):
            def key(graph, batch):
                result, engines = cached_model(graph,providers,batch)
                self.assertEqual(engines[0][1]['ModelCacheDirectory'],str(Path(root).resolve()))
                return onnx.load_model_from_string(result).metadata_props[0].value
            self.assertEqual(key(data,1),key(data,1))
            self.assertNotEqual(key(data,1),key(data,5))
            self.assertNotEqual(key(data,1),key(onnx.ModelProto(producer_name='two').SerializeToString(),1))
            self.assertNotIn('ModelCacheDirectory',providers[0][1])
            self.assertEqual(cached_model(data,['CPUExecutionProvider'],1)[0],data)
