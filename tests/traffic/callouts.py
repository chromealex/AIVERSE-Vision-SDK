"""Frame-local civil traffic overlay checks. Geometry uses xyxy pixel coordinates."""
from math import isfinite


def valid(rect, width, height):
    x, y, r, b = rect[:4]
    return all(map(isfinite, (x, y, r, b))) and 0 <= x < r <= width and 0 <= y < b <= height


def overlap(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def crosses(a, b):
    """Proper intersection of two leader segments, excluding shared endpoints."""
    def side(p, q, r):
        return (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])
    p, q = a
    r, s = b
    return side(p, q, r)*side(p, q, s) < 0 and side(r, s, p)*side(r, s, q) < 0


def cuts(line, rect):
    """Clip the segment against a closed rectangle, including collinear touches."""
    lo, hi = 0., 1.
    for axis in (0, 1):
        start = line[0][axis]
        delta = line[1][axis] - start
        low, high = rect[axis], rect[axis+2]
        if delta == 0:
            if not low <= start <= high:
                return False
            continue
        a, b = sorted(((low-start)/delta, (high-start)/delta))
        lo, hi = max(lo, a), min(hi, b)
        if lo > hi:
            return False
    return True


def geometry(box, center):
    x, y, r, b = box[:4]
    u, v = center
    mid = (x+r)/2
    above = v < y
    start = (max(u-45, min(mid, u+45)), v+16 if above else v-16)
    return (u-56, v-17, u+56, v+17), (start, (mid, y if above else b))


def inspect_frame(boxes, captions, width=1280, height=720):
    """Count collision events without hiding any detections or captions."""
    if any(not valid(b, width, height) for b in boxes):
        raise ValueError('invalid vehicle box')
    seen = []
    counts = dict(boxes=len(boxes), captions=len(captions), outside=0, badgeOnBox=0,
                  badgeOnBadge=0, crossingLeaders=0, leaderOnBadge=0, leaderOnOtherBox=0)
    for i, center in captions.items():
        if type(i) is not int or not 0 <= i < len(boxes) or not all(map(isfinite, center)):
            raise ValueError('invalid caption reference or center')
        tag, line = geometry(boxes[i], center)
        counts['outside'] += not valid(tag, width, height)
        counts['badgeOnBox'] += sum(overlap(tag, box) for box in boxes)
        counts['leaderOnOtherBox'] += sum(cuts(line, box) for j, box in enumerate(boxes) if j != i)
        for other, link in seen:
            counts['badgeOnBadge'] += overlap(tag, other)
            counts['crossingLeaders'] += crosses(line, link)
            counts['leaderOnBadge'] += cuts(line, other) + cuts(link, tag)
        seen.append((tag, line))
    return counts
