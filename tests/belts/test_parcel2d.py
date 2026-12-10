import hashlib
import json
import unittest
from unittest.mock import patch

from parcel2d import annotations, bounds, SPLITS


class Parcel2DTests(unittest.TestCase):
    def decode(self, polygon):
        image = dict(width=1280, height=960, file_path='sample/a/00_rgb.png', id=3)
        data = json.dumps(dict(images=[image], annotations=[dict(
            image_id=3, category_name='normal box', iscrowd=0, segmentation=[polygon])])).encode()
        with patch.dict(SPLITS, sample=(1, 1, hashlib.sha256(data).hexdigest())):
            return annotations(data, 'sample')

    def test_scale_and_order(self):
        names, polys = self.decode([320, 240, 640, 240, 640, 720, 320, 720])
        self.assertEqual(names, ['parcel2d_real/sample/a/00_rgb.png'])
        self.assertEqual(bounds(polys[0][0]), [76, 76, 76, 152])

    def test_split_integrity(self):
        for split in SPLITS:
            with self.assertRaisesRegex(ValueError, 'Unexpected'):
                annotations(b'{}', split)

    def test_bad_polygon(self):
        for p in ([0, 0, 20], [0, 0, 1300, 0, 1, 1], [1, 2, 1, 2, 1, -3]):
            with self.assertRaises(ValueError):
                self.decode(p)
