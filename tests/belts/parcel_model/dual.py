"""Cross-check full-frame parcel proposals at two patch resolutions."""
from pathlib import Path
from extract import Frozen
from equipment import EquipmentFilter
from head import torch, parcel_head
from score import candidates
from refiner import ParcelRefiner
from neighbours import distinct, overlap, recover, relaxed


def cross_scale_proposals(coarse, fine):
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
    return proposals


def suppress(proposals, minimum, result=None):
    if result is None:
        result = []
    for box, score in sorted(proposals, key=lambda a: -a[1]):
        if score >= minimum and all(overlap(box, r) < .45 for r in result):
            result.append(box)
    return result


def reconcile(coarse, fine, minimum=.52):
    return suppress(cross_scale_proposals(coarse, fine), minimum)


def select_refined(proposals, refined):
    # Existing detections get priority over weaker candidates in crowded scenes.
    # Do not let a rejected crop change which original score its neighbour uses.
    main = [item for item, (_, score) in zip(refined, proposals) if score >= .52]
    extra = [item for item, (_, score) in zip(refined, proposals) if score < .52]
    return suppress(extra, .70, suppress(main, .60))


def orientation_consensus(first, second):
    """Undo transpose and quarter turn, retaining one pair per distinct parcel."""
    left = [[y, x, h, w] for x, y, w, h in first]
    right = [[y, 304-x-w, h, w] for x, y, w, h in second]
    pairs = sorted(((overlap(a, b), i, j) for i, a in enumerate(left)
                    for j, b in enumerate(right)), key=lambda row: -row[0])
    result = []
    used_left, used_right = set(), set()
    for iou, i, j in pairs:
        if iou < .60:
            break
        if i in used_left or j in used_right:
            continue
        if all(distinct(left[i], existing) for existing in result):
            result.append(left[i])
            used_left.add(i)
            used_right.add(j)
    return result


def retry_empty(batch, base, detect):
    """Do not change populated frames. Skip the costlier check without proposals."""
    empty = [i for i, row in enumerate(base) if not row]
    if not empty:
        return base
    first = detect(batch[empty].transpose(2, 3).contiguous())
    selected = [(i, row) for i, row in zip(empty, first, strict=True) if row]
    if not selected:
        return base
    indices = [i for i, _ in selected]
    second = detect(batch[indices].flip(2).transpose(2, 3).contiguous())
    result = list(base)
    for (i, row), other in zip(selected, second, strict=True):
        result[i] = orientation_consensus(row, other)
    return result


class DualDetector:
    def __init__(self, backbone, device, refine=True, neighbours=True, geometry=True, equipment=True, appearance=True, retry=False, parcel_weights=None):
        self.equipment = EquipmentFilter() if equipment and geometry and neighbours and refine else None
        self.retry = retry
        self.geometry = geometry
        self.appearance = appearance and self.equipment is not None
        self.neighbours = neighbours and refine
        self.refiner = ParcelRefiner(device) if refine else None
        self.models = []
        for grid, name in [(32, 'head.pt'), (48, 'large.pt')]:
            model = parcel_head()
            weights = parcel_weights if grid == 32 and parcel_weights else Path(__file__).with_name(name)
            model.load_state_dict(torch.load(weights,
                                              weights_only=True, map_location='cpu'))
            self.models.append((Frozen(backbone, device, grid), model.eval().to(device)))

    @torch.inference_mode()
    def __call__(self, batch):
        result = self.detect(batch)
        return retry_empty(batch, result, self.detect) if self.retry else result

    def detect(self, batch):
        def run(index, data):
            encoder, model = self.models[index]
            features = encoder(data).half().float()
            maps = model(features).cpu().numpy()
            return [candidates(row) for row in maps], features, maps
        coarse, _, coarse_maps = run(0, batch)
        active = [i for i, row in enumerate(coarse) if any(s >= .5 for _, s in row)]
        result = [[] for _ in coarse]
        if active:
            fine, features, fine_maps = run(1, batch[active])
            if self.refiner is None:
                for i, row in zip(active, fine):
                    result[i] = reconcile(coarse[i], row)
            else:
                proposals = [[(b, s) for b, s in cross_scale_proposals(coarse[i], row) if s >= .15]
                             for i, row in zip(active, fine)]
                refined = self.refiner(features, proposals)
                for i, before, after in zip(active, proposals, refined):
                    result[i] = select_refined(before, after)
                if self.neighbours:
                    rows, splits = [], []
                    for i, fine_map in zip(active, fine_maps):
                        first = relaxed(coarse_maps[i]) if result[i] or self.appearance else []
                        second = relaxed(fine_map) if first else []
                        splits.append(len(first))
                        rows.append(first + second if second else [])
                    checked = self.refiner(features, rows)
                    for i, split, raw, verified in zip(active, splits, rows, checked):
                        result[i] = recover(result[i], split, raw, verified, geometry=self.geometry)
            if self.equipment is not None:
                filtered = self.equipment(features, [result[i] for i in active])
                if self.appearance:
                    filtered = self.equipment.restore(features, filtered, splits, checked)
                for i, row in zip(active, filtered, strict=True):
                    result[i] = row
        return result
