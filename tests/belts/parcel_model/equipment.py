"""Reject known sorting equipment only when parcel appearance is a poor match."""
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F


def descriptors(features, rows):
    """Pool the central nine samples of each box in frame order."""
    if features.shape != (len(rows), 768, 48, 48):
        raise ValueError('Expected one fine feature map per frame')
    n = max(map(len, rows), default=0)
    if not n:
        return torch.empty((0, 768))
    xy = np.zeros((len(rows), n, 4), np.float32)
    for i, row in enumerate(rows):
        if row:
            xy[i, :len(row)] = row
    boxes = torch.from_numpy(xy).to(features.device)
    axis = torch.tensor([.3, .5, .7], device=features.device)
    grid = torch.stack([axis.repeat(3), axis.repeat_interleave(3)], -1)
    uv = (boxes[:, :, None, :2] + boxes[:, :, None, 2:] * grid) / 152 - 1
    # The encoder can return channels-last storage. Metal grid sampling
    # requires contiguous NCHW here, including when a batch has one frame.
    sampled = F.grid_sample(features.contiguous(), uv.clamp(-47/48, 47/48),
                            align_corners=False)
    mask = torch.arange(n)[None, :] < torch.tensor(list(map(len, rows)))[:, None]
    return sampled.mean(-1).cpu().transpose(1, 2)[mask]


class EquipmentFilter:
    def __init__(self):
        bank = torch.load(Path(__file__).with_name('equipment.pt'),
                          map_location='cpu', weights_only=True)
        self.robot = F.normalize(bank['robot'])
        self.parcel = F.normalize(bank['parcel'])

    def __call__(self, features, rows):
        samples = F.normalize(descriptors(features, rows))
        robot = (samples @ self.robot.T).amax(1)
        parcel = (samples @ self.parcel.T).amax(1)
        reject = iter(((robot >= .75) & (robot - parcel >= .17)).tolist())
        return [[box for box in row if not next(reject)] for row in rows]
