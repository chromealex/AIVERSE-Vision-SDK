"""Refine box geometry using local appearance from the fine parcel encoder."""
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from head import conv


def verifier():
    return nn.Sequential(
        nn.BatchNorm2d(768), nn.Dropout2d(.25), conv(768, 96, k=1),
        conv(96, 64), conv(64, 48, 2), conv(48, 48), conv(48, 32, 2),
        nn.Flatten(), nn.Linear(128, 5),
    )


def patches(features, boxes, ids):
    """Sample a padded 8x8 patch per proposal without replicating the feature map."""
    if not ids:
        return None
    if features.shape[1:] != (768, 48, 48):
        raise ValueError('Expected fine parcel features')
    if len(ids) != len(boxes) or min(ids) < 0 or max(ids) >= len(features) or sorted(ids) != ids:
        raise ValueError('Expected proposals grouped by frame')
    edge = (torch.arange(8, dtype=torch.float32, device=features.device)+.5)/8*1.6-.3
    grid = torch.stack([edge.repeat(8), edge.repeat_interleave(8)], dim=-1)
    count = np.bincount(ids, minlength=len(features))
    packed = np.zeros((len(count), max(count), 4), np.float32)
    pos = np.arange(len(ids)) - np.repeat(np.cumsum(count)-count, count)
    packed[ids, pos] = boxes
    bounds = torch.from_numpy(packed).to(features.device)
    uv = (bounds[:, :, None, :2]+bounds[:, :, None, 2:]*grid)/152-1
    # Clamp to border pixel centres on devices without border padding.
    sample = F.grid_sample(features.contiguous(), uv.clamp(-47/48, 47/48), align_corners=False)
    return sample.permute(0, 2, 1, 3)[ids, pos].reshape(-1, 768, 8, 8)


def adjust(box, correction, fraction=.7):
    x, y, w, h = box
    u, v, dw, dh = correction
    cx, cy = x+w*(.5+fraction*u), y+h*(.5+fraction*v)
    dx, dy = w*.5*np.exp(fraction*dw), h*.5*np.exp(fraction*dh)
    l, t, r, b = map(round, np.clip([cx-dx, cy-dy, cx+dx, cy+dy], 0, 304))
    return [l, t, r-l, b-t]


class ParcelRefiner:
    def __init__(self, device):
        path = Path(__file__).with_name('refiner.pt')
        self.net = verifier()
        self.net.load_state_dict(torch.load(path, weights_only=True, map_location='cpu'))
        self.net = self.net.eval().to(device)

    def __call__(self, features, rows):
        ids = [i for i, row in enumerate(rows) for _ in row]
        if not ids:
            return rows
        boxes = [box for row in rows for box, _ in row]
        x = patches(features, boxes, ids)
        prediction = torch.cat([self.net(chunk) for chunk in x.split(128)])
        prediction[:, 0] = prediction[:, 0].sigmoid()
        predictions = iter(prediction.cpu().tolist())
        result = []
        for row in rows:
            refined = []
            for box, score in row:
                confidence, *offsets = next(predictions)
                updated = adjust(box, offsets)
                valid = min(updated[2:]) >= 4
                refined.append((updated, (score+confidence)/2 if valid else 0.))
            result.append(refined)
        return result
