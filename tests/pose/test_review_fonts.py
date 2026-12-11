from unittest import TestCase
from unittest.mock import patch, sentinel

from review_fonts import review_font


class ReviewFontTest(TestCase):
    def setUp(self):
        review_font.cache_clear()
        self.addCleanup(review_font.cache_clear)

    def test_selects_both_fallback_faces_and_reuses_loaded_size(self):
        def local_font(name, size):
            if name == 'DejaVuSans-Bold.ttf':
                return sentinel.bold
            if name == 'DejaVuSans.ttf':
                return sentinel.regular
            raise OSError('Unavailable')

        with patch('review_fonts.ImageFont.truetype', side_effect=local_font) as load:
            self.assertIs(review_font(20), sentinel.bold)
            self.assertIs(review_font(20, bold=False), sentinel.regular)
            attempts = load.call_count
            self.assertIs(review_font(20), sentinel.bold)
            self.assertEqual(load.call_count, attempts)

    def test_explains_missing_font(self):
        with patch('review_fonts.ImageFont.truetype', side_effect=OSError):
            with self.assertRaisesRegex(OSError, 'Install Arial, Liberation Sans or DejaVu Sans'):
                review_font(20)
