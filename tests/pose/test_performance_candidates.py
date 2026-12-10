"""Preserve NMS-eligible candidates across varied occupancy and tied scores."""
from importlib.util import find_spec
from unittest import TestCase, skipUnless

import numpy as np
from compact import _trim_padding


@skipUnless(find_spec('onnx'), 'Optional fast batch dependency')
class CandidateTests(TestCase):
    def test_prefilter_keeps_exact_eligible_indices_and_scores(self):
        from onnx import helper as h, TensorProto as T, checker
        import onnxruntime as rt
        name = 'max_scores'
        node = h.make_node('TopK', [name,'limit'], ['values','indices'], axis=1)
        graph = h.make_graph([node], 'check',
            [h.make_tensor_value_info(name,T.FLOAT,[None,6])],
            [h.make_tensor_value_info('values',T.FLOAT,[None,None]),
             h.make_tensor_value_info('indices',T.INT64,[None,None])],
            [h.make_tensor('limit',T.INT64,[1],[4])])
        model = h.make_model(graph, opset_imports=[h.make_opsetid('',11)], ir_version=8)
        original = rt.InferenceSession(model.SerializeToString(), providers=['CPUExecutionProvider'])
        _trim_padding(model, name, .14)
        checker.check_model(model)
        compact = rt.InferenceSession(model.SerializeToString(), providers=['CPUExecutionProvider'])
        for scores, expected in [
            ([[0]*6]*3, 1),
            ([[.14,.15,.15,0,0,0],[.5,.4,.3,0,0,0]], 3),
            ([[.8,.7,.6,.5,.5,.5]], 4),
            ([[.15,.15,.14,0,0,0],[.1,0,0,0,0,0]], 2),
        ]:
            feed = {name:np.array(scores,dtype=np.float32)}
            values, indices = compact.run(None,feed)
            self.assertEqual(values.shape,(len(scores),expected))
            old_values, old_indices = original.run(None,feed)
            np.testing.assert_array_equal(values,old_values[:,:expected])
            np.testing.assert_array_equal(indices,old_indices[:,:expected])
            self.assertFalse((old_values[:,expected:]>=.15).any())
