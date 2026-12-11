"""Offline geometry check for additional contour-verified carton instances."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from carton_contour_agreement import raster


def carton_outline(runs):
    mask = raster(runs).astype(np.uint8)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if len(contours) != 1:
        return False
    contour = contours[0]
    area = cv2.contourArea(contour)
    if area <= 0 or area < 0.96 * cv2.contourArea(cv2.convexHull(contour)):
        return False
    perimeter = cv2.arcLength(contour, True)
    polygon = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
    if not 4 <= len(polygon) <= 6 or not cv2.isContourConvex(polygon):
        return False
    return cv2.contourArea(polygon) >= 0.94 * area


def filter_rows(baseline, verified):
    for line, candidate_line in zip(baseline, verified, strict=True):
        base, candidate = map(json.loads, (line, candidate_line))
        n = len(base['runs'])
        if base['image'] != candidate['image'] or base['runs'] != candidate['runs'][:n]:
            raise ValueError('Expected original frame and original mask prefix')
        extra = candidate['runs'][n:]
        yield dict(image=base['image'], runs=base['runs'] + [mask for mask in extra if carton_outline(mask)])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('baseline', 'verified', 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    with args.baseline.open() as baseline, args.verified.open() as verified, args.output.open('x') as out:
        for row in filter_rows(baseline, verified):
            print(json.dumps(row, separators=(',', ':')), file=out)
