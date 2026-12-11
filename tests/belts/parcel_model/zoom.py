"""Recheck small rejected neighbours in selected overlapping image crops."""
import torch
from torch.nn.functional import interpolate

from neighbours import aligned, distinct, overlap

SIDE = 192
OFFSETS = [(x, y) for x in (0, 304-SIDE) for y in (0, 304-SIDE)]


def eligible(base, box, score):
    x, y, w, h = box
    return (score >= .50 and min(w, h) >= 4 and max(w, h) <= 64
            and min(x, y, 304-x-w, 304-y-h) >= .75*max(w, h)
            and all(distinct(box, q) for q in base)
            and any(aligned(box, q) for q in base))


def restore(offset, box):
    x, y = offset
    l, t, w, h = box
    # Reject truncation at interior seams before mapping both corners back.
    if ((x and l < 5) or (y and t < 5) or (not x and l+w > 299)
            or (not y and t+h > 299)):
        return None
    a, b, c, d = [round(n*SIDE/304) for n in (l, t, l+w, t+h)]
    return [x+a, y+b, c-a, d-b]


def merge(base, candidates, views, vetoes=()):
    result = list(base)
    for box, _ in sorted(candidates, key=lambda row: -row[1]):
        matches = [(overlap(box, b), offset, b) for offset, b in views
                   if overlap(box, b) >= .65]
        if not matches:
            continue
        score, offset, b = max(matches)
        if score < .75 and not any(other != offset and overlap(b, a) >= .75
                                   for _, other, a in matches):
            continue
        if not any(aligned(box, anchor) and aligned(b, anchor) for anchor in base):
            continue
        if all(distinct(b, q) for q in result) and all(distinct(b, q) for q in vetoes):
            result.append(b)
    return result


def retry_zoom(batch, base, proposals, detect, vetoes=None):
    """Run only tiles containing a candidate centre, with at most eight per batch."""
    # Enlarging an equipment crop can make it look like a parcel again.
    # Honor the original rejection both before scanning and after remapping.
    if vetoes is None:
        vetoes = [[] for _ in base]
    candidates = [[(b, s) for b, s in row if eligible(anchors, b, s)
                   and all(distinct(b, q) for q in blocked)]
                  for anchors, row, blocked in zip(base, proposals, vetoes, strict=True)]
    jobs = [(i, (x, y)) for i, row in enumerate(candidates) for x, y in OFFSETS
            if any(x <= l+w/2 < x+SIDE and y <= t+h/2 < y+SIDE
                   for (l, t, w, h), _ in row)]
    views = [[] for _ in base]
    for start in range(0, len(jobs), 8):
        group = jobs[start:start+8]
        crops = torch.stack([batch[i, :, y:y+SIDE, x:x+SIDE] for i, (x, y) in group])
        enlarged = interpolate(crops.float(), size=(304, 304), mode='bilinear',
                               align_corners=False)
        for (i, offset), boxes in zip(group, detect(enlarged), strict=True):
            for box in boxes:
                mapped = restore(offset, box)
                if mapped is not None:
                    views[i].append((offset, mapped))
    return [merge(*row) for row in zip(base, candidates, views, vetoes, strict=True)]
