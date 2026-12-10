"""Repair isolated offline dropouts only when the carton itself is unchanged."""
from neighbours import distinct, overlap
import numpy as np


def bridge(images, rows, timestamps):
    left, middle, right = rows
    if not left or not right or not middle:
        return middle
    if not 0 < timestamps[1]-timestamps[0] <= 100000 or not 0 < timestamps[2]-timestamps[1] <= 100000:
        return middle
    result = list(middle)
    for a in left:
        if not all(distinct(a, p) for p in result):
            continue
        choices = [p for p in right if overlap(a, p) >= .70]
        if len(choices) != 1:
            continue
        b = choices[0]
        if sum(overlap(p, b) >= .70 for p in left) != 1:
            continue
        box = [round((u+v)/2) for u, v in zip(a, b)]
        if not all(distinct(box, p) and distinct(b, p) for p in result):
            continue
        x, y, w, h = box
        if min(w, h) < 10:
            continue
        chips = [im[y:y+h, x:x+w].astype(np.int16) for im in images]
        if max(np.abs(chips[1]-chips[k]).mean() for k in (0, 2)) <= 10:
            result.append(box)
    return result


class GapWindow:
    """Hold only three source frames and never feed a repair back into inference."""
    def __init__(self):
        from collections import deque
        self.window = deque(maxlen=3)

    def push(self, rgb, row, timestamp):
        self.window.append((rgb.copy(), row, timestamp))
        if len(self.window) == 3:
            return bridge(*zip(*self.window))
        return None
