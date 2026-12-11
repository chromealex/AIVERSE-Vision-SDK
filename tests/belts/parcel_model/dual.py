"""Cross-check full-frame parcel proposals at two patch resolutions."""
from pathlib import Path
from extract import Frozen
from zoom import retry_zoom
from equipment import EquipmentFilter
from head import torch, parcel_head
from score import candidates
from refiner import ParcelRefiner
from neighbours import aligned, distinct, overlap, recover, relaxed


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


def fill_gaps(base, first, second):
    """Append only parcels supported by two views and two original neighbours."""
    result = list(base)
    for box in orientation_consensus(first, second):
        x, y, w, h = box
        if min(x, 304-x-w) < .2*w or min(y, 304-y-h) < .2*h:
            continue
        anchors = [b for b in base if aligned(box, b)]
        if len(anchors) < 2:
            continue
        if not any(max(w/u, u/w, h/v, v/h) < 1.5 for _, _, u, v in anchors):
            continue
        if all(distinct(box, b) for b in result):
            result.append(box)
    return result


def corroborate(result, first, second, proposals):
    """Keep distinct refined proposals with consistent support in both views."""
    left = [[y, x, h, w] for x, y, w, h in first]
    right = [[y, 304-x-w, h, w] for x, y, w, h in second]
    output = list(result)
    for box, score in sorted(proposals, key=lambda item: -item[1]):
        if score < .60 or not all(distinct(box, other) for other in output):
            continue
        if not left or not right:
            break
        a = max(left, key=lambda other: overlap(box, other))
        b = max(right, key=lambda other: overlap(box, other))
        if min(overlap(box, a), overlap(box, b), overlap(a, b)) < .65:
            continue
        merged = [round(sum(values)/3) for values in zip(box, a, b)]
        merged[2] = min(304-merged[0], merged[2])
        merged[3] = min(304-merged[1], merged[3])
        if all(distinct(merged, other) for other in output):
            output.append(merged)
            left.remove(a)
            right.remove(b)
    return output


def retry_gaps(batch, base, detect, proposals=None):
    indices = [i for i, row in enumerate(base) if len(row) >= 2]
    if not indices:
        return base
    first = detect(batch[indices].transpose(2, 3).contiguous())
    pending = [(i, row) for i, row in zip(indices, first, strict=True) if row]
    if not pending:
        return base
    subset = batch[[i for i, _ in pending]]
    second = detect(subset.flip(2).transpose(2, 3).contiguous())
    result = list(base)
    for (i, row), other in zip(pending, second, strict=True):
        result[i] = fill_gaps(base[i], row, other)
        if proposals is not None:
            result[i] = corroborate(result[i], row, other, proposals[i])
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


def reduce_frame(batch, side):
    # CPU antialiasing is identical for Metal and CPU inputs.
    data = torch.nn.functional.interpolate(batch.cpu().float(), size=(side, side),
                                           mode='bilinear', align_corners=False, antialias=True)
    margin = (304-side)//2
    return torch.nn.functional.pad(data.round().byte(), (margin,)*4, value=114).to(batch.device)


def restore_scale(boxes, side):
    offset = (304-side)//2
    result = []
    for x, y, w, h in boxes:
        # Keep the entire 20% Studio mask context inside real image pixels.
        if (min(x-offset, offset+side-x-w) < .2*w or
                min(y-offset, offset+side-y-h) < .2*h):
            continue
        l, t, r, b = [round((v-offset)*304/side) for v in (x, y, x+w, y+h)]
        result.append([l, t, r-l, b-t])
    return result


def retry_reduced(batch, base, detect):
    """Recover large cartons only on empty frames with two consistent views."""
    indices = [i for i, boxes in enumerate(base) if not boxes]
    if not indices:
        return base
    first = detect(reduce_frame(batch[indices], 152))
    candidates = [(i, restore_scale(row, 152)) for i, row in zip(indices, first, strict=True)]
    pending = [(i, boxes) for i, boxes in candidates if boxes]
    if not pending:
        return base
    second = detect(reduce_frame(batch[[i for i, _ in pending]], 190))
    result = list(base)
    for (i, boxes), other in zip(pending, second, strict=True):
        support = restore_scale(other, 190)
        pairs = sorted(((overlap(a, b), j, k) for j, a in enumerate(boxes)
                        for k, b in enumerate(support)), reverse=True)
        used, confirmed = set(), []
        for iou, j, k in pairs:
            if iou < .65:
                break
            if k not in used and all(distinct(boxes[j], b) for b in confirmed):
                confirmed.append(boxes[j])
                used.add(k)
        result[i] = confirmed
    return result


class DualDetector:
    def __init__(self, backbone, device, refine=True, neighbours=True, geometry=True, equipment=True, appearance=True, retry=False, parcel_weights=None, reduced=False, gaps=False, zoom=False):
        self.equipment = EquipmentFilter() if equipment and geometry and neighbours and refine else None
        self.retry = retry
        self.reduced = reduced
        self.gaps = gaps
        self.zoom = zoom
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
        proposals = [[] for _ in batch] if self.gaps or self.zoom else None
        vetoes = [[] for _ in batch] if self.zoom else None
        if self.zoom:
            result = self.detect(batch, proposals, vetoes)
        else:
            result = self.detect(batch, proposals) if proposals is not None else self.detect(batch)
        if self.retry:
            result = retry_empty(batch, result, self.detect)
        if self.reduced:
            result = retry_reduced(batch, result, self.detect)
        if self.gaps:
            result = retry_gaps(batch, result, self.detect, proposals)
        return retry_zoom(batch, result, proposals, self.detect, vetoes) if self.zoom else result

    def detect(self, batch, evidence=None, vetoes=None):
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
                    if evidence is not None:
                        evidence[i] = after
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
                if vetoes is not None:
                    for i, kept in zip(active, filtered, strict=True):
                        vetoes[i] = [box for box in result[i] if box not in kept]
                if self.appearance:
                    filtered = self.equipment.restore(features, filtered, splits, checked)
                for i, row in zip(active, filtered, strict=True):
                    result[i] = row
        return result
