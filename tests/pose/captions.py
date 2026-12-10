"""Short-lived badge state for one offline render. No appearance or identity features."""
from math import hypot
from statistics import median

from nearby import body


def offset(a, b):
    # Compare joint types, not left/right assignments, which can flip at low resolution.
    changes = []
    for j in range(5, 17, 2):
        def midpoint(p):
            pair = [p[k] for k in (j,j+1) if k in p]
            return tuple(map(median, zip(*pair))) if pair else None
        first, second = midpoint(a), midpoint(b)
        if first and second:
            changes.append((second[0]-first[0], second[1]-first[1]))
    if len(changes) < 2:
        return None
    dx, dy = map(median, zip(*changes))
    return dx, dy, median(hypot(x-dx,y-dy) for x,y in changes)


def span(pose):
    _,_,l,t,r,b = body(pose)
    return max(1, r-l, b-t)


class Captions:
    """Reserve absent labels for five frames without drawing a missing skeleton."""
    def __init__(self):
        self.labels = {}
        self.number = 0
        self.positions = {}
        self.visible = []

    def assign(self, poses):
        options = []
        for number, (old, vx, vy, age) in self.labels.items():
            for i, pose in enumerate(poses):
                movement = offset(old, pose)
                if movement is None:
                    continue
                dx, dy, scatter = movement
                scale = min(span(pose), span(old))
                limit = max(15, .41*scale) * (1+.25*age)
                error = hypot(dx-vx*min(age+1, 2), dy-vy*min(age+1, 2))
                if error > limit or scatter > max(8,.32*scale):
                    continue
                cost = (error + .55*scatter)/limit + .11*age
                options.append((cost,number,i,dx/(age+1),dy/(age+1)))
        assigned = {}
        used = set()
        for _, number, i, dx, dy in sorted(options):
            if number in used or i in assigned:
                continue
            used.add(number)
            assigned[i] = number
            self.labels[number] = poses[i], dx, dy, 0
        for number in list(self.labels):
            if number not in used:
                pose, vx, vy, age = self.labels[number]
                if age >= 5:
                    del self.labels[number]
                else:
                    self.labels[number] = pose, vx, vy, age+1
        for i, pose in enumerate(poses):
            if i not in assigned:
                self.number += 1
                assigned[i] = self.number
                self.labels[self.number] = pose, 0, 0, 0
        self.visible = [assigned[i] for i in range(len(poses))]
        self.positions = {n: pos for n, pos in self.positions.items() if n in self.labels}
        return self.visible

    def place(self, points, width, height, layout):
        from nearby import place
        reserved = {i:self.positions[n] for i,n in enumerate(self.visible) if n in self.positions}
        place(points, width, height, layout, reserved=reserved)
        self.positions.update(zip(self.visible, layout, strict=True))
