"""Trim zero padding before RTMO's per-candidate joint decoder."""
import hashlib


def compact(data):
    if hashlib.sha256(data).hexdigest() != 'd0703d40d19f3921da51ae725402d5fdae4d2478c7442072d3101bd396f370d8':
        raise ValueError('Fast batches require the verified RTMO-S graph')
    try:
        import onnx
    except ImportError as exc:
        raise RuntimeError('Install onnx==1.17.0 for --fast-batches') from exc
    graph = onnx.load_model_from_string(data)
    _trim_padding(graph)
    onnx.checker.check_model(graph)
    return graph.SerializeToString()


def _trim_padding(graph):
    from onnx import helper as h, TensorProto as T
    nodes = graph.graph.node
    (idx, top), = [(i, n) for i, n in enumerate(nodes)
                   if n.op_type == 'TopK' and n.input[0] == 'onnx::Shape_1344']

    def op(name, inputs, dest, **kw):
        return h.make_node(name, inputs, [dest], **kw)
    # The original graph sizes every tile by the sum of hits across all tiles.
    # Keep the largest per-tile count above .18 (the lowest consumer uses .20).
    # Retain at least one slot for empty inputs, and respect the original cap.
    block = [
        op('Constant', [], 'cutoff', value=h.make_tensor('threshold', T.FLOAT, [], [.18])),
        op('Greater', [top.input[0], 'cutoff'], 'above'),
        op('Cast', ['above'], 'integer_hits', to=T.INT64),
        op('ReduceSum', ['integer_hits'], 'counts', axes=[1], keepdims=0),
        op('ReduceMax', ['counts'], 'maximum', axes=[0], keepdims=1),
        op('Constant', [], 'one_hit', value=h.make_tensor('one', T.INT64, [1], [1])),
        op('Less', ['maximum', 'one_hit'], 'empty_rows'),
        op('Where', ['empty_rows', 'one_hit', 'maximum'], 'needed'),
        op('Less', ['needed', top.input[1]], 'smaller'),
        op('Where', ['smaller', 'needed', top.input[1]], 'compact_count'),
    ]
    top.input[1]='compact_count'
    for i, node in enumerate(block):
        nodes.insert(idx+i, node)
