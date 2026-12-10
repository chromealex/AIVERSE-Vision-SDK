"""Optional Tesseract tests, skipped when only the base reader is installed."""
import unittest
from unittest.mock import patch

from PIL import Image

try:
    import tesserocr
except ModuleNotFoundError:
    tesserocr = None

if tesserocr:
    from photo_ocr import consensus, digit_band
    from check_print import inspect_photo
    from test_reader import CODE, OTHER, label


@unittest.skipUnless(tesserocr, 'Install requirements-ocr.txt for the photo OCR audit')
class PhotoTests(unittest.TestCase):
    def test_vote_is_independent_of_ground_truth_and_fails_closed(self):
        wrong_check = CODE[:-1] + '0'
        self.assertIsNone(consensus([CODE] * 2))
        self.assertIsNone(consensus([CODE, OTHER] * 3))
        self.assertIsNone(consensus([wrong_check] * 4 + [CODE] * 3))
        self.assertEqual(consensus([OTHER] * 4 + [CODE] * 3), OTHER)

    def test_no_candidate_for_tiny_crop(self):
        self.assertIsNone(digit_band(Image.new('L', (50, 20))))

    def test_ocr_receives_pixels_only_and_can_disagree(self):
        api = object()
        with patch('check_print.recognize_print', return_value=OTHER) as read:
            self.assertEqual(inspect_photo(label(), api), (CODE, OTHER))
            image, context = read.call_args.args
            self.assertIsInstance(image, Image.Image)
            self.assertIs(context, api)
            self.assertEqual(read.call_args.kwargs, {})

    def test_no_read_for_blank_frame(self):
        with patch('check_print.recognize_print') as read:
            self.assertEqual(inspect_photo(Image.new('L', (500, 300)), None), (None, None))
            read.assert_not_called()
