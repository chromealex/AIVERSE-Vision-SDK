"""Short, symmetric screen-space filter for the fixed offline pose demo.

No IDs or motion model. A slot is just the current left-to-right display order.
A cut, a missing joint or a change in pose count breaks the averaging window.
"""
from collections import deque
from math import dist
from statistics import mean


def left_to_right(points):
    return sorted(points, key=lambda pose: mean(x for x, _ in pose.values()))


def smooth(previous, current, following):
    if not current or not len(previous) == len(current) == len(following):
        return current
    result = []
    for a, b, c in zip(previous, current, following):
        output = b.copy()
        xs, ys = zip(*b.values())
        extent = max(max(xs)-min(xs), max(ys)-min(ys))
        limit = min(28, max(6, .18*extent))
        common = a.keys() & b.keys() & c.keys()
        near = [j for j in common if max(dist(a[j], b[j]), dist(c[j], b[j])) <= limit]
        if len(near) >= max(3, len(b)*.5):
            for j in near:
                # A centred 1:2:1 filter preserves constant-speed movement.
                # Cap the correction even when a slot changes abruptly.
                mid = tuple((x+2*y+z)/4 for x,y,z in zip(a[j], b[j], c[j]))
                delta = dist(b[j], mid)
                amount = min(1., min(5., max(1.5, .04*extent))/delta) if delta else 1.
                output[j] = tuple(x + amount*(y-x) for x,y in zip(b[j], mid))
        result.append(output)
    return result


def display_window(frames):
    """Yield the centre frame with one future frame. Never fill gaps."""
    previous = []
    pending = None
    for frame in frames:
        points = left_to_right(frame[-1])
        if pending is not None:
            yield pending, previous, current, points
            previous = current
        pending, current = frame, points
    if pending is not None:
        yield pending, previous, current, []


class Stability:
    """Compare local second differences for identical visible slot/joint triples."""
    def __init__(self):
        self.window = deque(maxlen=3)
        self.count = self.adjusted = self.samples = 0
        self.raw = self.filtered = self.max_shift = 0.

    def add(self, raw, shown):
        if len(raw) != len(shown):
            raise ValueError('Pose count changed on display')
        for a,b in zip(raw,shown):
            if a.keys() != b.keys():
                raise ValueError('Visible joints changed on display')
            for j in a:
                shift = dist(a[j], b[j])
                self.count += 1
                self.adjusted += int(shift > 0)
                self.max_shift = max(self.max_shift, shift)
        if self.window and len(raw) != len(self.window[-1][0]):
            self.window.clear()
        self.window.append((raw, shown))
        if len(self.window) != 3:
            return
        for slot in range(len(raw)):
            a,b,c = (pair[0][slot] for pair in self.window)
            for j in a.keys() & b.keys() & c.keys():
                self.samples += 1
                values = []
                for i in range(2):
                    p,q,r = (pair[i][slot][j] for pair in self.window)
                    values.append(dist(q, tuple((x+y)/2 for x,y in zip(p,r))))
                self.raw += values[0]
                self.filtered += values[1]

    def summary(self):
        return dict(visibleJoints=self.count, adjustedJoints=self.adjusted,
                    maxShiftPx=round(self.max_shift, 3), samples=self.samples,
                    rawDeviationPx=round(self.raw/self.samples, 4) if self.samples else None,
                    displayedDeviationPx=round(self.filtered/self.samples, 4) if self.samples else None)
