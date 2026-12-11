"""Refit the shipped parcel head, optionally adapting its last spatial convolution."""
import argparse
import base64
import io
import json
from pathlib import Path
import zipfile

import numpy as np
from PIL import Image
import torch
from torch.nn import functional as F

from train_carton_patch import detector
from train_dense_parcels import SIDE, target, training_names


def fit(archive, output, adapt_features=False):
    torch.manual_seed(715)
    torch.set_num_threads(4)
    model = detector()
    split = -3 if adapt_features else -1
    backbone, head = model[:split], model[split:]
    features, targets = [], []
    with zipfile.ZipFile(archive) as source, torch.no_grad():
        train, dense = training_names(source.namelist())
        names = train + dense
        for start in range(0, len(names), 32):
            images = []
            for name in names[start:start + 32]:
                with Image.open(io.BytesIO(source.read(name))) as image:
                    images.append(np.asarray(image.convert('RGB').resize((304, 304), Image.Resampling.BICUBIC)))
                labels = source.read(name.replace('images/', 'labels/')[:-3] + 'txt')
                targets.append(target(labels.splitlines()))
            rgb = torch.from_numpy(np.stack(images)).permute(0, 3, 1, 2).float()
            resized = F.interpolate(rgb, (SIDE, SIDE), mode='bilinear', align_corners=False)
            features.append(backbone((resized - 128) / 96))
    features = torch.cat(features)
    targets = torch.from_numpy(np.stack(targets))
    optimizer = torch.optim.AdamW(head.parameters(), lr=0.0007)
    for _ in range(4):
        for batch in torch.randperm(len(features)).split(32):
            pred = head(features[batch])
            quality, regression = targets[batch].split([1, 4], dim=1)
            logits = pred[:, :1]
            score_loss = F.binary_cross_entropy_with_logits(logits, quality, reduction='none')
            box_loss = F.smooth_l1_loss(pred[:, 1:], regression, beta=0.15, reduction='none')
            loss = (score_loss * (logits.sigmoid() - quality).square() + 0.55 * quality * box_loss.sum(1, keepdim=True)).sum()
            optimizer.zero_grad()
            (loss / quality.sum().clamp(min=1)).backward()
            optimizer.step()

    source = (Path(__file__).resolve().parents[2] / 'warehouse/dense-parcel-weights.js').read_text()
    prefix, data = source.split('const denseParcelLayers=', 1)
    layers, end = json.JSONDecoder().raw_decode(data)
    tuned_convs = [layer for layer in head if isinstance(layer, torch.nn.Conv2d)]
    for conv, entry in zip(tuned_convs, layers[-len(tuned_convs):]):
        weights = conv.weight.detach().flatten(1)
        scales = weights.abs().amax(1).clamp(min=1e-8) / 127
        quantized = (weights / scales[:, None]).round().to(torch.int8)
        packed = torch.stack((scales, conv.bias.detach())).numpy().astype('<f4').tobytes() + quantized.numpy().tobytes()
        entry[-1] = base64.b64encode(packed).decode()
    output.write_text(prefix + 'const denseParcelLayers=' + json.dumps(layers) + data[end:])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--adapt-features', action='store_true')
    args = parser.parse_args()
    fit(args.archive, args.output, args.adapt_features)
