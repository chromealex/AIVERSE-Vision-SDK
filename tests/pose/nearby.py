"""Frame-local caption placement. Remember drawing positions for one frame only."""
from math import hypot
from statistics import mean

HEIGHT = 37
WIDTH = 174


def body(pose):
    torso = [pose[i] for i in (5, 6, 11, 12) if i in pose] or list(pose.values())
    x, y = map(mean, zip(*torso))
    xs, ys = zip(*pose.values())
    return x, y, min(xs), min(ys), max(xs), max(ys)


def anchor(x, y, bx, by):
    return max(bx+10, min(x, bx+WIDTH-10)), max(by, min(y, by+HEIGHT))


def place(points, w, h, previous, *, reserved=None):
    boxes = list(map(body, points))
    used = []
    output = [None] * len(points)
    free = set(range(len(previous))) if reserved is None else set()
    # Reserve nearby existing labels first, even if the display order changes.
    prior = {} if reserved is None else dict(reserved)
    for d, i, j in sorted((hypot(x-u, y-v), i, j)
                          for i, (x, y, *_) in enumerate(boxes)
                          for j, (u, v, _, _) in enumerate(previous) if j in free):
        if d < 56 and j in free and i not in prior:
            prior[i] = previous[j]
            free.remove(j)
    for i in [*prior, *(k for k in range(len(points)) if k not in prior)]:
        x, y, left, top, right, bottom = boxes[i]
        options = []
        old = prior.get(i)
        def consider(bx, by, penalty):
            bx = max(8, min(w-WIDTH-8, round(bx)))
            by = max(8, min(h-HEIGHT-8, round(by)))
            if any(abs(bx-a) < WIDTH+7 and abs(by-b) < HEIGHT+7 for a, b in used):
                return
            cover = any(bx < r+6 and bx+WIDTH > l-6 and by < b+6 and by+HEIGHT > t-6
                        for _, _, l, t, r, b in boxes)
            ax, ay = anchor(x, y, bx, by)
            cost = hypot(ax-x, ay-y) + .22*abs(bx+WIDTH/2-x) + 2000*cover + penalty
            if old:
                delta = hypot(bx-old[2], by-old[3])
                cost += min(300, 3*delta) + max(0, delta-15) + 10*max(0, hypot(ax-x, ay-y)-115)
            options.append((cost, bx, by))
        if old:
            _, _, a, b = old
            dx, dy = x-old[0], y-old[1]
            # Offer short moves before switching sides when new bodies enter.
            for sx, sy in ((0,0), (0,-8), (0,8), (-8,0), (8,0), (0,-16), (0,16), (-16,0), (16,0)):
                consider(a+sx, b+sy, 0)
            # Dampen small reversals and bound diagonal motion as a vector.
            # When the leader gets too long, let the label catch up.
            dx = dx if abs(dx)>3 else 0
            dy = dy if abs(dy)>3 else 0
            distance = hypot(dx, dy)
            ax, ay = anchor(x, y, a, b)
            limit = max(7, hypot(x-ax, y-ay)-100)
            scale = min(1, limit/distance) if distance else 0
            consider(a + scale*dx, b + scale*dy, -30)
        for row in range(4):
            for shift in (0, -WIDTH*.4, WIDTH*.4, -WIDTH, WIDTH):
                consider(x-WIDTH/2+shift, top-HEIGHT-25-row*46, 0)
                consider(x-WIDTH/2+shift, bottom+22+row*46, 18)
            for bx in (left-WIDTH-25, right+25):
                consider(bx, y-HEIGHT/2+row*46, 14)
                consider(bx, y-HEIGHT/2-row*46, 14)
        if not options or min(options)[0] >= 2000:
            for by in range(8, h-HEIGHT-7, 45):
                for bx in range(8, w-WIDTH-7, 46):
                    consider(bx, by, 30)
        if options:
            _, bx, by = min(options)
        else:
            # Search edges between badges when the coarse grid is exhausted.
            # If no free rectangle fits, minimize the overlapping area first.
            xs = {8, max(8, w-WIDTH-8)}
            ys = {8, max(8, h-HEIGHT-8)}
            for a, b in used:
                xs.update(max(8, min(w-WIDTH-8, a+shift)) for shift in (-WIDTH-7, WIDTH+7))
                ys.update(max(8, min(h-HEIGHT-8, b+shift)) for shift in (-HEIGHT-7, HEIGHT+7))

            def crowd_cost(position):
                bx, by = position
                area = sum(max(0, WIDTH+7-abs(bx-a)) * max(0, HEIGHT+7-abs(by-b))
                           for a, b in used)
                ax, ay = anchor(x, y, bx, by)
                return area, hypot(ax-x, ay-y), bx, by

            bx, by = min(((a, b) for a in xs for b in ys), key=crowd_cost)
        used.append((bx, by))
        output[i] = (x, y, bx, by)
    previous[:] = output
    return output
