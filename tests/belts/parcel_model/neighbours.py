"""Recover adjacent parcels only with independent support at both scales."""
from score import candidates


def overlap(a, b):
    x, y, w, h = a
    l, t, rw, rh = b
    area = max(0, min(x+w, l+rw)-max(l, x)) * max(0, min(y+h, t+rh)-max(t, y))
    return area / (w*h + rw*rh - area)


def aligned(a, b):
    """Require a similar-sized neighbour with at least half a side in common."""
    x, y, w, h = a
    l, t, u, v = b
    if max(w/u, u/w, h/v, v/h) >= 2:
        return False
    dx = (abs(x+w/2-l-u/2)-(w+u)/2)/min(w, u)
    dy = (abs(y+h/2-t-v/2)-(h+v)/2)/min(h, v)
    return (dx <= -.5 and dy <= .3) or (dy <= -.5 and dx <= .3)


def distinct(a, b):
    """Reject duplicate boxes and proposals nested inside a larger parcel."""
    x, y, w, h = a
    l, t, u, v = b
    area = max(0, min(x+w, l+u)-max(x, l))*max(0, min(y+h, t+v)-max(y, t))
    return area < .60*min(w*h, u*v) and area < .35*(w*h+u*v-area)


STRONG_EVIDENCE = .825


def recover(base, coarse_count, proposals, refined, *, geometry=True):
    if not base or not 0 < coarse_count < len(proposals):
        return base
    if len(proposals) != len(refined):
        raise ValueError('Mismatched parcel verification results')
    support = [[], []]
    reliable = [[], []]
    ranked = []
    pairs = [[], []]
    for i, ((raw, prior), (box, blended)) in enumerate(zip(proposals, refined)):
        if blended < .5:
            continue
        scale = int(i >= coarse_count)
        support[scale].append(raw)
        if prior >= .5 and blended >= .60:
            reliable[scale].append(raw)
        # ParcelRefiner returns an equal blend with the original score.
        evidence = 2*blended - prior
        if geometry and blended >= .55 and evidence >= .75:
            pairs[scale].append((raw, box, evidence))
        score = .15*prior + .85*evidence
        if score >= STRONG_EVIDENCE:
            ranked.append((box, score))
    # Require both heads to support the original neighbour too. Otherwise
    # a weak machine component can seed more detections on the same machine.
    anchors = [b for b in base if all(any(overlap(b, raw) >= .5 for raw in scale)
                                      for scale in reliable)]
    result = list(base)
    for box, _ in sorted(ranked, key=lambda p: -p[1]):
        x, y, w, h = box
        # The Studio mask crop extends 20% beyond every edge. Missing
        # context near a frame boundary can turn a partial object into a box.
        if min(x, 304-x-w) < .2*w or min(y, 304-y-h) < .2*h:
            continue
        if not all(distinct(box, r) for r in result):
            continue
        if not all(any(overlap(box, raw) >= .5 for raw in scale) for scale in support):
            continue
        # A recovered neighbour cannot seed further detections.
        if any(aligned(box, r) for r in anchors):
            result.append(box)
    # Both raw boxes must support the same corrected boundaries. Preserve
    # the priority of earlier results and never grow a chain of neighbours.
    # Reserve weak pairs for crowded frames. A speculative addition must
    # not set the maximum parcel size in the scene (e.g. a robot arm).
    if geometry and anchors and len(base) >= 4:
        largest = max(w*h for _, _, w, h in base)
        for box in consensus(pairs):
            if box[2]*box[3] > largest:
                continue
            if (all(distinct(box, r) for r in result)
                    and any(aligned(box, r) for r in anchors)):
                result.append(box)
    return result


def consensus(pairs):
    """Check the mean corrected box against both independent raw boxes."""
    ranked = []
    for raw, a, first in pairs[0]:
        for other, b, second in pairs[1]:
            # Agreement alone can outline a gripper next to a package.
            # Require strong appearance evidence from at least one crop.
            if max(first, second) < STRONG_EVIDENCE:
                continue
            if overlap(a, b) < .5:
                continue
            box = [round((u + v) / 2) for u, v in zip(a, b)]
            x, y, w, h = box
            if min(x, 304-x-w) < .2*w or min(y, 304-y-h) < .2*h:
                continue
            agreement = min(overlap(box, raw), overlap(box, other))
            if agreement >= .80:
                ranked.append((box, agreement))
    return [b for b, _ in sorted(ranked, key=lambda p: -p[1])]


def relaxed(row):
    # Bound crop memory even for very noisy frames.
    return candidates(row, conf=.07, nms=.60)[:64]
