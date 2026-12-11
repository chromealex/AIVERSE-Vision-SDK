"""Render frame-local reference numbers and one-to-one matches for a sorting review."""
import cv2
import numpy as np


def text(canvas, label, position, size, color=(235, 239, 242)):
    cv2.putText(canvas, label, position, cv2.FONT_HERSHEY_SIMPLEX, size, color, 1, cv2.LINE_AA)


def panel(image, masks, labels, title):
    view = cv2.resize(image, (608, 608), interpolation=cv2.INTER_CUBIC)
    canvas = cv2.copyMakeBorder(view, 60, 0, 0, 0, cv2.BORDER_CONSTANT, value=(37, 29, 22))
    text(canvas, title, (18, 38), .85)
    badges = []
    for mask, (label, color) in zip(masks, labels, strict=True):
        raster = cv2.resize(mask.astype(np.uint8), (608, 608), interpolation=cv2.INTER_NEAREST)
        contours, _ = cv2.findContours(raster, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(canvas[60:], contours, -1, color, 2, cv2.LINE_AA)
        if not contours:
            continue
        distance = cv2.distanceTransform(cv2.copyMakeBorder(raster, 1, 1, 1, 1, cv2.BORDER_CONSTANT),
                                         cv2.DIST_L2, 3)
        _, _, _, (x, y) = cv2.minMaxLoc(distance)
        badges.append((x-1, y+59, label, color))
    occupied = []
    for cx, cy, label, color in badges:
        for dy in (0, -22, 22, -44, 44):
            for dx in (0, 30, -30, 60, -60):
                x = max(3, min(573, cx-10+dx))
                y = max(78, min(664, cy+5+dy))
                if all(abs(x-px) >= 30 or abs(y-py) >= 21 for px, py in occupied):
                    break
            else:
                continue
            break
        occupied.append((x, y))
        cv2.line(canvas, (cx, cy), (x+10, y-5), color, 1, cv2.LINE_AA)
        cv2.rectangle(canvas, (x-2, y-15), (x+24, y+3), (35, 29, 24), -1)
        text(canvas, label, (x, y), .48, color)
    return canvas


def render_sample(image, refs, masks, name, scores):
    good, missed, extra = (173, 235, 99), (54, 199, 255), (113, 109, 255)
    paired = dict(scores['pairs'])
    inverse = {pred: ref for ref, pred in paired.items()}
    left = [(str(i+1), good if i in paired else missed) for i in range(len(refs))]
    right = [(str(inverse[i]+1), good) if i in inverse else ('+', extra) for i in range(len(masks))]
    views = cv2.hconcat((panel(image, refs, left, 'Manual reference'), panel(image, masks, right, 'SDK prediction')))
    canvas = cv2.copyMakeBorder(views, 0, 86, 0, 0, cv2.BORDER_CONSTANT, value=(37, 29, 22))
    filename, frame = name.rsplit('#', 1)
    text(canvas, f'{filename}   /   Frame {frame}', (18, 700), .68)
    text(canvas, f"Matched {len(paired)}/{len(refs)}    Extra {len(masks)-len(paired)}    "
         f"Touching pairs separated {scores['both_matched']}/{scores['touching_pairs']}", (450, 700), .65)
    text(canvas, 'Frame-local labels', (18, 737), .55)
    text(canvas, 'Matched (same number)', (245, 737), .55, good)
    text(canvas, 'Missed reference', (520, 737), .55, missed)
    text(canvas, 'Extra prediction (+)', (740, 737), .55, extra)
    return canvas
