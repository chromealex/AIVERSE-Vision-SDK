import base64
import io
import unittest
from PIL import Image
from review_parcels import compare_boxes, examples, improved


def photo(group, split):
    buf = io.BytesIO()
    Image.new('RGB', (32, 32)).save(buf, format='PNG')
    return dict(image='data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode(),
                reviewed=True, source=group, split=split,
                objects=[dict(kind='parcel', points=[[0, 0], [.5, 0], [.5, .5]])])


def read(*photos):
    return list(examples(dict(format='aiverse.review.1', photos=photos)))


class DatasetTests(unittest.TestCase):
    def test_isolation(self):
        row = photo('one', 'train')
        self.assertEqual(len(read(row, dict(row, reviewed=False), dict(row, objects=[dict(kind='user/X')]),
                                  dict(row, split='test', source='other', image=None))), 1)
        with self.assertRaisesRegex(ValueError, 'mixed'):
            read(row, dict(row, split='val'))
        with self.assertRaisesRegex(ValueError, 'Repeated'):
            read(row, dict(row, split='val', source='second'))

    def test_malformed_polygon(self):
        row = photo('one', 'train')
        row['objects'][0]['points'][0][0] = -1
        with self.assertRaisesRegex(ValueError, 'polygon'):
            read(row)

    def test_validation_requires_real_gain(self):
        box = [1, 1, 20, 20]
        self.assertEqual(compare_boxes([box, box], [box]), (1, 1))
        empty = dict(matched=0, false=0)
        self.assertFalse(improved(empty, empty))
        self.assertFalse(improved(empty, dict(matched=1, false=1)))
        self.assertTrue(improved(empty, dict(matched=1, false=0)))
