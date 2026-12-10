"""Cross-check full-frame parcel proposals at two patch resolutions."""
from pathlib import Path
from extract import Frozen
from head import torch, parcel_head
from score import candidates


def overlap(a, b):
    x, y, w, h = a
    l, t, rw, rh = b
    area = max(0, min(x+w, l+rw)-max(l, x)) * max(0, min(y+h, t+rh)-max(t, y))
    return area / (w*h + rw*rh - area)


def reconcile(coarse, fine, minimum=.52):
    # The fine model alone is prone to false alarms on empty conveyor footage.
    if not any(score >= .5 for _, score in coarse):
        return []
    used, proposals = set(), []
    for rect, score in coarse:
        q, k = max(((overlap(rect, box), j) for j, (box, _) in enumerate(fine)
                    if j not in used), default=(0, -1))
        if q < .35:
            proposals.append((rect, score-.13))
            continue
        used.add(k)
        other, weight = fine[k]
        box = [round((a*score + b*weight)/(score+weight)) for a, b in zip(rect, other)]
        box[2] = min(box[2], 304-box[0])
        box[3] = min(box[3], 304-box[1])
        proposals.append((box, (score+weight)/2 + .14*(q-.5)))
    proposals.extend((r, s-.13) for j, (r, s) in enumerate(fine) if j not in used)
    result = []
    for box, score in sorted(proposals, key=lambda a: -a[1]):
        if score >= minimum and all(overlap(box, r) < .45 for r in result):
            result.append(box)
    return result


class DualDetector:
    def __init__(self, backbone, device):
        self.models = []
        for grid, name in [(32, 'head.pt'), (48, 'large.pt')]:
            model = parcel_head()
            model.load_state_dict(torch.load(Path(__file__).with_name(name),
                                              weights_only=True, map_location='cpu'))
            self.models.append((Frozen(backbone, device, grid), model.eval().to(device)))

    @torch.inference_mode()
    def __call__(self, batch):
        def run(index, data):
            encoder, model = self.models[index]
            return [candidates(row) for row in model(encoder(data).half().float()).cpu().numpy()]
        coarse = run(0, batch)
        active = [i for i, row in enumerate(coarse) if any(s >= .5 for _, s in row)]
        result = [[] for _ in coarse]
        if active:
            for i, fine in zip(active, run(1, batch[active])):
                result[i] = reconcile(coarse[i], fine)
        return result
