"""Offline checks for a single upright EAN-13 crop with a printed digit line.

Only the status is returned. Images, decoded text and intermediate crops stay
in memory. This narrow OCR baseline supports separated printed digits, not
addresses, handwriting or arbitrary label layouts.
"""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import zxingcpp as zx


def valid_ean13(text):
    if len(text) != 13 or not text.isascii() or not text.isdecimal():
        return False
    return sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(text)) % 10 == 0


def spans(active):
    edges = np.flatnonzero(np.diff(np.r_[False, active, False]))
    return list(zip(edges[::2], edges[1::2]))


def glyph(mask):
    image = Image.fromarray(mask.astype(np.uint8) * 255)
    return np.asarray(image.crop(image.getbbox()).resize((24, 32), Image.Resampling.BILINEAR),
                      dtype=np.float32) / 255


@lru_cache(maxsize=1)
def templates():
    # The reference alphabet is shipped with Pillow, independent of OS fonts.
    font = ImageFont.load_default(size=48)
    chars = []
    for digit in '0123456789':
        image = Image.new('L', (64, 64))
        ImageDraw.Draw(image).text((0, 0), digit, font=font, fill=255)
        chars.append(glyph(np.asarray(image) > 127))
    return np.stack(chars)


def printed_code(mask):
    rows = spans(mask.any(axis=1))
    if len(rows) != 2:
        return None
    top, bottom = rows[-1]
    if bottom - top < 18:
        return None
    line = mask[top:bottom]
    columns = spans(line.any(axis=0))
    if len(columns) != 13:
        return None
    digits = []
    for left, right in columns:
        if right - left < 4:
            return None
        sample = glyph(line[:, left:right])
        distances = np.mean(np.abs(templates() - sample), axis=(1, 2))
        best, second = np.argsort(distances)[:2]
        if distances[best] > .18 or distances[second] - distances[best] < .025:
            return None
        digits.append(str(best))
    return ''.join(digits)


def verify(image, *, expected=None):
    gray = np.asarray(image.convert('L'))
    low, high = np.percentile(gray, [5, 95])
    # Require contrast and sharp bar transitions, even if ZXing can guess a code.
    bar_region = gray[:max(1, gray.shape[0] // 2)]
    gradients = np.abs(np.diff(bar_region.astype(np.int16), axis=1))
    if high - low < 80 or np.max(gradients, initial=0) < 60:
        return 'poor_quality'
    codes = zx.read_barcodes(gray, formats=zx.BarcodeFormat.EAN13)
    if len(codes) != 1 or not valid_ean13(codes[0].text):
        return 'unreadable_barcode'
    if expected is not None and codes[0].text != expected:
        return 'mismatch'
    text = printed_code(gray < (low + high) / 2)
    if not text:
        return 'unreadable_digits'
    if not valid_ean13(text):
        return 'invalid_check_digit'
    return 'verified' if codes[0].text == text else 'mismatch'


def _locate(frame):
    # ZXing scans both axes. Extra views cover diagonal bars. Return only one
    # view to avoid duplicate counts. An ambiguous view must not be retried
    # until only one code happens to remain.
    for angle in (0, 45, -45, 30, -30):
        view = (frame.rotate(angle, resample=Image.Resampling.BICUBIC,
                             expand=True, fillcolor=255) if angle else frame)
        codes = zx.read_barcodes(view, formats=zx.BarcodeFormat.EAN13)
        if not codes:
            # Glare and bright padding may bias the adaptive threshold.
            codes = zx.read_barcodes(view, formats=zx.BarcodeFormat.EAN13,
                                     binarizer=zx.Binarizer.FixedThreshold)
        if codes:
            return view, codes
    return frame, []


def _upright(view, code):
    # On a skewed code ZXing reports the first and last successful scan lines,
    # not the physical corners. Their midpoints estimate the bar direction.
    p = code.position
    a, b, c, d = (p.top_left, p.top_right, p.bottom_right, p.bottom_left)
    dx, dy = b.x - a.x, b.y - a.y
    width = np.hypot(dx, dy) + 1
    angle = np.arctan2(dy, dx)
    along = np.hypot(c.x + d.x - a.x - b.x, c.y + d.y - a.y - b.y) / 2
    if along > width * .15:
        tilt = np.arctan2(a.x + b.x - c.x - d.x, c.y + d.y - a.y - b.y)
        if np.cos(tilt - angle) < 0:
            tilt += np.pi
        if np.cos(tilt - angle) > .86:
            angle = tilt
    cx, cy = sum(t.x for t in (a, b, c, d)) / 4, sum(t.y for t in (a, b, c, d)) / 4
    # Include quiet zones, missed top/bottom scan lines and the digits below.
    w, h = round(width * 1.24), round(along + width * .54)
    co, si = np.cos(angle), np.sin(angle)
    left, top = w / 2, along / 2 + width * .16
    return view.transform((w, h), Image.Transform.AFFINE,
                          (co, -si, cx - left * co + top * si,
                           si, co, cy - left * si - top * co),
                          resample=Image.Resampling.BICUBIC, fillcolor=255)


def verify_frame(image, *, expected=None):
    """Find one EAN-13 in a full frame. Optional reference is for offline QA.

    The first status checks the bars against a supplied reference if present.
    The second checks printed digits independently. Neither exposes the code.
    """
    view, codes = _locate(image.convert('L'))
    if len(codes) != 1:
        return ('ambiguous' if codes else 'not_found', 'not_checked')
    code = codes[0]
    if not valid_ean13(code.text):
        return ('invalid_check_digit', 'not_checked')
    if expected is not None and code.text != expected:
        return ('reference_mismatch', 'not_checked')
    return ('decoded', verify(_upright(view, code), expected=code.text))
