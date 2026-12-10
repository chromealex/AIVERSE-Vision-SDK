"""Run from this directory with python -B -m unittest -v."""
import unittest

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import zxingcpp as zx

from reader import valid_ean13, verify, verify_frame

CODE = '4006381333931'
OTHER = '5901234123457'


def label(code=CODE, print_text=None, size=40):
    bars = np.asarray(zx.write_barcode(zx.BarcodeFormat.EAN13, code, width=525, height=190))
    image = Image.new('L', (bars.shape[1], bars.shape[0] + size + 30), 255)
    image.paste(Image.fromarray(bars), (0, 0))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=size)
    for i, digit in enumerate(code if print_text is None else print_text):
        draw.text((40 + 37 * i, bars.shape[0] + 8), digit, font=font, fill=0)
    return image


class ReaderTests(unittest.TestCase):
    def test_checksum(self):
        for text in (CODE, OTHER, '0123456789012'):
            self.assertTrue(valid_ean13(text))
        for text in ('', CODE[:-1], CODE + '0', CODE[:-1] + '0', CODE[:-1] + '１', CODE[:-1] + 'A'):
            self.assertFalse(valid_ean13(text))

    def test_printed_numbers_match_barcode(self):
        for code in (CODE, OTHER, '1234567890128'):
            for size in (36, 40, 46):
                with self.subTest(code=code, size=size):
                    self.assertEqual(verify(label(code, size=size)), 'verified')

    def test_distinct_valid_codes_rejected(self):
        self.assertEqual(verify(label(print_text=OTHER)), 'mismatch')

    def test_bad_printed_checksum_rejected(self):
        self.assertEqual(verify(label(print_text=CODE[:-1] + '0')), 'invalid_check_digit')

    def test_missing_and_incomplete_digits(self):
        for text in ('', CODE[:-1]):
            self.assertEqual(verify(label(print_text=text)), 'unreadable_digits')

    def test_damaged_bars(self):
        image = label()
        ImageDraw.Draw(image).rectangle((145, 0, 310, 275), fill=255)
        self.assertEqual(verify(image), 'unreadable_barcode')

    def test_bad_barcode_checksum_rejected(self):
        image = label()
        # Copy only the final 7-module EAN digit from a different valid code.
        # ZXing renders 11 quiet modules on the left at this fixture size.
        module = image.width // 113
        box = (96 * module, 0, 103 * module, 275)
        image.paste(label(OTHER).crop(box), box)
        self.assertEqual(verify(image), 'unreadable_barcode')

    def test_blur_low_contrast_and_blank(self):
        blurred_bars = label()
        blurred_bars.paste(blurred_bars.crop((0, 0, blurred_bars.width, 275))
                           .filter(ImageFilter.GaussianBlur(6)), (0, 0))
        for image in (blurred_bars, label().filter(ImageFilter.GaussianBlur(6)),
                      label().point(lambda v: 130 + v // 5), Image.new('L', (300, 180), 255)):
            self.assertEqual(verify(image), 'poor_quality')


class FrameTests(unittest.TestCase):
    def frame(self, angle, **kwargs):
        frame = Image.new('L', (1200, 900), 180)
        rotated = label(**kwargs).rotate(angle, resample=Image.Resampling.BICUBIC,
                                          expand=True, fillcolor=255)
        frame.paste(rotated, (97, 105))
        return frame

    def test_find_and_compare_rotated_label(self):
        for angle in (0, 5, 10, 15, 20, 30, 45, 60, 90, 120, 135, 180, 270, 315):
            with self.subTest(angle=angle):
                self.assertEqual(verify_frame(self.frame(angle), expected=CODE),
                                 ('decoded', 'verified'))

    def test_reference_and_print_mismatch(self):
        self.assertEqual(verify_frame(self.frame(45), expected=OTHER),
                         ('reference_mismatch', 'not_checked'))
        self.assertEqual(verify_frame(self.frame(90, print_text=OTHER)),
                         ('decoded', 'mismatch'))

    def test_empty_and_ambiguous_frames(self):
        frame = Image.new('L', (1400, 900), 255)
        self.assertEqual(verify_frame(frame), ('not_found', 'not_checked'))
        frame.paste(label(), (25, 30))
        frame.paste(label(OTHER), (740, 410))
        self.assertEqual(verify_frame(frame), ('ambiguous', 'not_checked'))


if __name__ == '__main__':
    unittest.main()
