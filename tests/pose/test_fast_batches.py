from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Lock
from unittest import TestCase
import importlib.util
import numpy as np
from PIL import Image

from backend import concurrent_tiles, load
from compact import compact
from readiness import audit
from test_readiness import sample


class FastBatchTests(TestCase):
    def test_hash_and_mode_guards(self):
        with self.assertRaisesRegex(ValueError, 'verified'):
            compact(b'wrong input')
        with self.assertRaisesRegex(ValueError, 'batched tiles'):
            load(Path('unused'), coreml=True, fast_batches=True)
        rows = sample()
        for row in rows.values():
            row.update(provider='coreml', batch_tiles=True, fast_batches=True)
        self.assertTrue(audit(rows.values())['fast_batches'])
        for bad in [False, 'true', 1]:
            rows['shop',1]['fast_batches'] = bad
            with self.assertRaisesRegex(ValueError, 'fast batch'):
                audit(rows.values())
        rows['shop',1].update(batch_tiles=False, fast_batches=True)
        with self.assertRaisesRegex(ValueError, 'fast batch'):
            audit(rows.values())

    def test_order_and_exclusive_buffers(self):
        parts = [Image.new('RGB', (32, 32), (i, 0, 0)) for i in range(13)]
        buffers = np.empty((3, 2, 3, 640, 640), np.float32)
        barrier,lock,live = Barrier(3,timeout=10),Lock(),set()
        class Session:
            def run(self, _, inputs):
                x = inputs['input']
                with lock:
                    if x.ctypes.data in live:
                        raise AssertionError('Aliased batches')
                    live.add(x.ctypes.data)
                barrier.wait()
                result = x[:,2,0,0].copy()
                with lock:
                    live.remove(x.ctypes.data)
                return result, [None]*len(x)
        with ThreadPoolExecutor(max_workers=5) as pool:
            got = list(concurrent_tiles(parts, pool, Session(), lambda im,m,b,j: int(b),
                                        lambda im: im.getpixel((0,0))[0], buffers))
        self.assertEqual(got, list(range(13)))
        self.assertFalse(live)

    def test_failure_waits_for_other_readers(self):
        parts = [Image.new('RGB', (16,16), (i,0,0)) for i in range(3)]
        buffers = np.empty((3,1,3,640,640), np.float32)
        finished = []
        class Session:
            def run(self, _, inputs):
                i = int(inputs['input'][0,2,0,0])
                if i == 0:
                    raise RuntimeError('failed batch')
                finished.append(i)
                return [i], [None]
        with ThreadPoolExecutor(max_workers=4) as pool:
            with self.assertRaisesRegex(RuntimeError,'failed batch'):
                list(concurrent_tiles(parts, pool, Session(), None, None, buffers))
            self.assertEqual(sorted(finished),[1,2])

    def test_padding_does_not_remove_accepted_scores(self):
        if not importlib.util.find_spec('onnx'):
            self.skipTest('Optional fast batch dependency')
        from onnx import helper as h, TensorProto as T, checker
        import onnxruntime as rt
        from compact import _trim_padding
        name = 'onnx::Shape_1344'
        node = h.make_node('TopK', [name,'limit'], ['values','indices'], axis=1)
        graph = h.make_graph([node], 'check',
            [h.make_tensor_value_info(name,T.FLOAT,[None,6])],
            [h.make_tensor_value_info('values',T.FLOAT,[None,None]),
             h.make_tensor_value_info('indices',T.INT64,[None,None])],
            [h.make_tensor('limit',T.INT64,[1],[4])])
        model = h.make_model(graph, opset_imports=[h.make_opsetid('',11)], ir_version=8)
        _trim_padding(model)
        checker.check_model(model)
        session = rt.InferenceSession(model.SerializeToString(), providers=['CPUExecutionProvider'])
        for scores, expected in [
            ([[0]*6]*3, 1),
            ([[.2,.3,.1,0,0,0],[.5,.4,.3,0,0,0]], 3),
            ([[.8,.7,.6,.5,.4,.3]], 4),
            ([[.18,.19,.2,0,0,0]], 2),
        ]:
            x = np.array(scores,dtype=np.float32)
            values,indices = session.run(None,{name:x})
            self.assertEqual(values.shape,(len(x),expected))
            np.testing.assert_array_equal(values,np.take_along_axis(x,indices,axis=1))
            for row, actual in zip(x,values):
                np.testing.assert_array_equal(sorted(row[row>=.2],reverse=True)[:4],actual[actual>=.2])

    def test_compare_fast_requires_same_mode_and_preserves_every_frame(self):
        import json
        from tempfile import TemporaryDirectory
        from compare_batches import compare
        from readiness import LENGTHS
        with TemporaryDirectory() as temp:
            normal, fast = (Path(temp)/name for name in ('regular','fast'))
            for folder in (normal,fast):
                folder.mkdir()
                rows = list(sample().values())
                for row in rows:
                    row.update(provider='coreml', batch_tiles=True, fast_batches=folder == fast)
                    if 'reference' in row or 'tiles' in row:
                        (folder / f"{row['key']}-{row['i']}.jpg").write_bytes(b'photo')
                for name in LENGTHS:
                    (folder/f'{name}.mp4').write_bytes(b'video')
                (folder/'frames.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
                (folder/'timing.json').write_text(json.dumps(dict(startup=1., wall=16.7,
                    clips={k: n/10 for k,n in LENGTHS.items()})))
            self.assertEqual(len(compare(normal,fast,fast=True)['identicalMedia']),34)
            with self.assertRaisesRegex(ValueError,'order'):
                compare(fast,normal,fast=True)
            with self.assertRaisesRegex(ValueError,'order'):
                compare(normal,fast)
            rows[3]['badges'] = [[0,0,1,1]]
            (fast/'frames.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
            with self.assertRaisesRegex(ValueError,'Different result'):
                compare(normal,fast,fast=True)
