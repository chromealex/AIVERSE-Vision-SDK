"""Refit native parcel convolutions with size weighting and optional dense-frame sampling."""
import argparse
import base64
import json
from pathlib import Path
import sys

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests/belts'))
from train_dense_parcels import SIDE, GRID, target


def load_network(source):
    text = source.read_text()
    layers, _ = json.JSONDecoder().raw_decode(text.split('const denseParcelLayers=', 1)[1])
    blocks = []
    channels = 3
    for stride, kernel, width, blob in layers:
        data = base64.b64decode(blob, validate=True)
        scales, biases = np.frombuffer(data[:8*width], '<f4').reshape(2, width)
        weights = np.frombuffer(data[8*width:], np.int8).reshape(width, channels, kernel, kernel)
        conv = nn.Conv2d(channels, width, kernel, stride, kernel//2)
        with torch.no_grad():
            conv.weight.copy_(torch.from_numpy(weights * scales[:, None, None, None]))
            conv.bias.copy_(torch.from_numpy(biases.copy()))
        blocks.append(conv)
        if kernel != 1:
            blocks.append(nn.ReLU())
        channels = width
    return text, layers, nn.Sequential(*blocks[:-1]).eval(), blocks[-1]


def pack_layer(conv):
    weights = conv.weight.detach().numpy().reshape(conv.out_channels, -1)
    scales = np.maximum(abs(weights).max(axis=1)/127, 1e-12).astype('<f4')
    packed = scales.tobytes() + conv.bias.detach().numpy().astype('<f4').tobytes()
    packed += np.rint(weights/scales[:, None]).clip(-127, 127).astype(np.int8).tobytes()
    return base64.b64encode(packed).decode()


def fit(dataset, output, small_weight, dense_repeat, tune_features):
    torch.manual_seed(714)
    torch.set_num_threads(3)
    names = json.loads((dataset/'names.json').read_text())
    polygons = json.loads((dataset/'polygons.json').read_text())
    if not names or len(names) != len(polygons) or not all(n.startswith('images/train/') for n in names):
        raise ValueError('Expected training images and annotations in matching order')
    text, layers, encoder, head = load_network(ROOT/'warehouse/dense-parcel-weights.js')
    if tune_features:
        encoder, tail = encoder[:-4], encoder[-4:]
        predictor = nn.Sequential(*tail, head)
    else:
        predictor = head
    frames = np.memmap(dataset/'test.rgb', mode='r', dtype=np.uint8).reshape(len(names), 304, 304, 3)
    batches = []
    with torch.no_grad():
        for start in range(0, len(names), 16):
            raw = torch.from_numpy(frames[start:start+16].copy()).permute(0, 3, 1, 2).float()
            resized = F.interpolate(raw, (SIDE, SIDE), mode='bilinear', align_corners=False)
            batches.append(encoder((resized - 128)/96))
    features = torch.cat(batches)
    truth = torch.from_numpy(np.stack([
        target(['0 ' + ' '.join(str(v/304) for v in polygon) for polygon in frame])
        for frame in polygons
    ]))
    width = 3 * truth[:, 3].exp() * 304/GRID
    height = 5 * truth[:, 4].exp() * 304/GRID
    weight = torch.where((truth[:, 0] > 0) & (torch.minimum(width, height) < 32), float(small_weight), 1.)
    dense = []
    for i, frame in enumerate(polygons):
        sizes = [np.ptp(np.asarray(polygon).reshape(-1, 2), axis=0).min() for polygon in frame]
        if sum(size < 32 for size in sizes) >= 4:
            dense.append(i)
    order = torch.cat((torch.arange(len(names)), torch.tensor(dense, dtype=torch.long).repeat(dense_repeat-1)))
    groups = [dict(params=head.parameters(), lr=.001)]
    if tune_features:
        groups.append(dict(params=tail.parameters(), lr=.0001))
    opt = torch.optim.AdamW(groups)
    for _ in range(12):
        for ix in order[torch.randperm(len(order))].split(32):
            out = predictor(features[ix])
            q = truth[ix, 0]
            cls = F.binary_cross_entropy_with_logits(out[:, 0], q, reduction='none')
            reg = F.smooth_l1_loss(out[:, 1:], truth[ix, 1:], beta=.15, reduction='none').sum(1)
            loss = (weight[ix] * (cls*(out[:, 0].sigmoid()-q).square() + .55*reg*q)).sum()/q.sum().clamp(min=1)
            opt.zero_grad()
            loss.backward()
            opt.step()
    trained = [conv for conv in predictor.modules() if isinstance(conv, nn.Conv2d)]
    for layer, conv in zip(layers[-len(trained):], trained, strict=True):
        old = layer[-1]
        if text.count(old) != 1:
            raise ValueError('Cannot identify the exported convolution')
        text = text.replace(old, pack_layer(conv))
    with output.open('x') as stream:
        stream.write(text)
    print(f'{len(names)} training frames; {int((weight > 1).sum())} upweighted positive cells')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--small-weight', type=int, choices=(1, 3), default=3)
    parser.add_argument('--dense-repeat', type=int, choices=(1, 5), default=1)
    parser.add_argument('--tune-features', action='store_true')
    fit(**vars(parser.parse_args()))
