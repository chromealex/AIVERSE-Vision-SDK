"""One-frame point-set evaluation. Manual pairs are unordered within each joint type."""
from itertools import permutations
from math import dist
from statistics import median

JOINTS = ("shoulder", "elbow", "wrist", "hip", "knee", "ankle")


def joint_matches(ref, predictions, tolerance):
    """Match without replacement. Maximize hits, then minimize total pixel error."""
    if len(ref) > 2 or len(predictions) > 2 or tolerance < 0:
        raise ValueError("invalid joint count or tolerance")
    n = min(len(ref), len(predictions))
    if not n:
        return [(p, None, None) for p in ref]
    candidates = []
    for order in permutations(range(len(ref)), n):
        for chosen in permutations(predictions, n):
            pairs = dict(zip(order, chosen))
            errors = [dist(ref[i], p) for i, p in pairs.items()]
            candidates.append((sum(e > tolerance for e in errors), sum(errors), pairs))
    best = min(candidates, key=lambda x: x[:2])[2]
    return [(p, best.get(i), dist(p, best[i]) if i in best else None)
            for i, p in enumerate(ref)]


def score(row, prediction, *, half_pixel=False):
    x0, y0, x1, y1 = row["box"]
    if x0 >= x1 or y0 >= y1 or set(row["points"]).difference(JOINTS):
        raise ValueError("invalid reference")
    tol = .10 * (y1 - y0)
    pairs = []
    # Integer centres paired with odd widths can place a visible shoulder
    # half a pixel past a box edge. Never move a joint or change PCK distance.
    margin = .5 if half_pixel else 0
    for name, points in row["points"].items():
        if any(not (x0-margin <= x <= x1+margin and y0-margin <= y <= y1+margin) for x, y in points):
            raise ValueError("point outside scoring box")
        j = 5 + 2 * JOINTS.index(name)
        pred = [prediction[i] for i in [j, j + 1] if i in prediction]
        pairs.extend((name, *match) for match in joint_matches(points, pred, tol))
    return [(k, p, q, d, tol) for k, p, q, d in pairs]


def summarize(pairs):
    errors = [d for _, _, _, d, _ in pairs if d is not None]
    hits = sum(d is not None and d <= tol for _, _, _, d, tol in pairs)
    strict = sum(d is not None and d <= tol/2 for _, _, _, d, tol in pairs)
    return dict(correct_at_5pct=strict, pck05=round(strict / len(pairs), 4) if pairs else None,
                reference=len(pairs), correct=hits, outside=len(errors)-hits,
                missing=len(pairs)-len(errors),
                pck10=round(hits / len(pairs), 4) if pairs else None,
                median_pixel_error=round(median(errors), 2) if errors else None)
