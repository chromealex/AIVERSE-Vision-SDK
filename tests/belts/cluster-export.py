"""Fold batch normalization and quantize each output channel of our local checkpoint."""
import base64, json, sys
import torch
from pathlib import Path
from torch.nn.utils import fuse_conv_bn_eval

net = torch.load(sys.argv[1], map_location='cpu', weights_only=False).eval()
layers = []
for i in range(0,len(net),3):
    conv = fuse_conv_bn_eval(net[i], net[i+1]) if i+1<len(net) else net[i]
    w = conv.weight.detach().flatten(1)
    scale = w.abs().amax(1).clamp(min=1e-8)/127
    packed = (w/scale[:,None]).round().to(torch.int8).numpy().tobytes()
    params = torch.stack([scale,conv.bias.detach()]).numpy().astype('<f4').tobytes()
    layers.append([conv.stride[0],conv.kernel_size[0],conv.out_channels,
                   base64.b64encode(params+packed).decode()])
printed = sys.argv[3:] == ['--printed-patch']
sorting = printed or sys.argv[3:] == ['--sorting']
dense = sorting or sys.argv[3:] == ['--dense']
patch = sys.argv[3:] == ['--carton-patch']
if sys.argv[3:] and not (dense or patch):
    raise ValueError('Expected --printed-patch, --sorting, --dense or --carton-patch')
name = 'printedPatchLayers' if printed else 'sortingLayers' if sorting else 'cartonPatchLayers' if patch else 'denseParcelLayers' if dense else 'clusterLayers'
gate = '' if dense or patch else Path(sys.argv[1]).with_name('gate.js').read_text()
notice = '// Package-Seg, CC BY 4.0. See README for attribution.\n'
if dense:
    notice += '// Sorting adaptation uses puheliang file-001, Apache-2.0. See README.\n'
Path(sys.argv[2]).write_text(notice+'const '+name+'='+json.dumps(layers)+';\n'+gate)
