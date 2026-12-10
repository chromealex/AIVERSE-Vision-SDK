"""Optional, offline OCR for the digit line under photographed EAN-13 bars.

The recognizer sees an upright grayscale image only. No expected digits or
barcode text enter line selection, character recognition or vote selection.
"""
from collections import Counter

import numpy as np
from PIL import Image, ImageFilter, ImageOps
from tesserocr import PSM

from reader import valid_ean13


def digit_band(image):
    """Estimate the bar-to-print transition in a reader._upright crop."""
    pixels = np.asarray(image, dtype=np.float32)
    height, width = pixels.shape
    if width < 130 or height < 40:
        return None
    # Bars contribute many horizontal transitions. Look for their strongest
    # drop near the last scan line, avoiding left/right packaging graphics.
    edges = np.abs(np.diff(pixels, axis=1))
    activity = edges[:, width // 7: -width // 7].sum(axis=1)
    end = height - round(width * .38 / 1.24)
    start, stop = max(end - int(.06 * width), 0), min(end + int(.11 * width), height)
    if stop <= start:
        return None
    radius = max(2, round(width * .01))
    drop = np.convolve(activity, np.r_[-np.ones(radius), np.ones(radius)], mode='same')
    y = start + int(np.argmax(drop[start:stop]))
    bottom = min(height, y + round(width * .091))
    if bottom - y < 12:
        return None
    return image.crop((0, y + 1, width, bottom))


def consensus(readings):
    # Vote before checking the check digit. Never repair a digit or choose
    # a lower-ranked, checksum-valid answer to fit a known product.
    counts = Counter(text for text in readings if len(text) == 13 and text.isascii()
                     and text.isdecimal())
    if not counts:
        return None
    winner, votes = counts.most_common(1)[0]
    if votes < 3 or votes * 2 <= sum(counts.values()) or not valid_ean13(winner):
        return None
    return winner


def recognize_print(image, api):
    line = digit_band(image)
    if line is None:
        return None
    api.ClearAdaptiveClassifier()
    api.SetVariable('tessedit_char_whitelist', '0123456789')
    # Compensate for shadows independently of the global contrast stretch.
    shade = np.asarray(line.filter(ImageFilter.GaussianBlur(6)), dtype=np.float32)
    flat = np.asarray(line, dtype=np.float32) - shade + 170
    readings = []
    for view in (ImageOps.autocontrast(line, cutoff=2), line,
                 Image.fromarray(np.uint8(np.clip(flat, 0, 255)))):
        for mode in (PSM.SINGLE_LINE, PSM.RAW_LINE):
            api.SetPageSegMode(mode)
            for scale in (2, 3):
                size = tuple(x * scale for x in line.size)
                enlarged = view.resize(size, Image.Resampling.LANCZOS)
                api.SetImage(ImageOps.expand(enlarged, 20, 255))
                readings.append(''.join(api.GetUTF8Text().split()))
    return consensus(readings)
