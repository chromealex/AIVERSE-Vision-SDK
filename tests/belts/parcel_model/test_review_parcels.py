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

    def test_loss_hidden_by_higher_total(self):
        from review_parcels import compare_instances, accepts
        gain = compare_instances([3], [({0}, 1)], [({0, 1}, 2)])
        swap = compare_instances([3], [({0}, 1)], [({1, 2}, 2)])
        self.assertEqual(swap['lostFrames'], [0])
        self.assertTrue(accepts(gain, gain))
        self.assertFalse(accepts(gain, swap))
        self.assertFalse(accepts(swap, gain))

    def test_false_positive_moves_to_empty_photo(self):
        from review_parcels import compare_instances, accepts
        result = compare_instances([2, 0], [({0}, 2), (set(), 0)], [({0, 1}, 2), (set(), 1)])
        self.assertEqual(result['extraFalseFrames'], [1])
        self.assertFalse(accepts(result, result))

    def test_studio_masks_and_empty_frames_across_batches(self):
        from review_parcels import assess, accepts, np
        image = np.full((304, 304, 3), 34, dtype=np.uint8)
        image[76:152, 76:152] = [190, 155, 110]
        polygon = dict(points=[[.25,.25],[.5,.25],[.5,.5],[.25,.5]])
        box = [76, 76, 76, 76]
        rows = [('val', image, None, [], [])]*24 + [('val', image, None, [box], [polygon])]
        reports = assess(rows, [[]]*25, [[]]*24 + [[box]])
        self.assertTrue(accepts(*reports), reports)
        self.assertEqual(reports[1]['after'], dict(matched=1, missed=0, false=0))

    def test_training_mosaics_keep_pixels_and_boxes_together(self):
        from review_parcels import mosaics, np, small_indices
        rows = []
        for i in range(1, 6):
            # Each colour identifies a different source and polygon width.
            rgb = np.full((304,304,3), i, dtype=np.uint8)
            poly = [[0,0],[.1*i,0],[.1*i,.25],[0,.25]]
            rows.append(('train' if i < 5 else 'val', rgb, None, [], [dict(points=poly)]))
        first = list(mosaics(rows))
        again = list(mosaics(rows[:4]))
        self.assertEqual(len(first), 4)
        for (im, target, boxes), (copy, labels, expected) in zip(first, again, strict=True):
            np.testing.assert_array_equal(im, copy)
            np.testing.assert_array_equal(target, labels)
            self.assertEqual(boxes, expected)
            self.assertEqual(set(np.unique(im)), {1,2,3,4})
            self.assertEqual(len(boxes), 4)
            self.assertTrue(target[0].any())
            cut = int(boxes[1][0])
            for x,y,w,h in boxes:
                ident = im[int(y), int(x), 0]
                self.assertAlmostEqual(w, (.1*ident)*(cut if not x else 304-cut))
                self.assertAlmostEqual(h, .25*(cut if not y else 304-cut))
        self.assertEqual(small_indices([[0,0,30,30], [0,0,29,30]]), {1})
        with self.assertRaisesRegex(ValueError, 'four'):
            list(mosaics(rows[1:]))

    def test_mosaic_mode_requires_real_small_mask_gain(self):
        from review_parcels import accepts, compare_instances
        gain = compare_instances([2], [({0}, 1)], [({0,1}, 2)])
        stable = dict(gain, small=dict(expected=1, before=1, after=1))
        self.assertTrue(accepts(gain, stable))
        self.assertFalse(accepts(gain, stable, require_small=True))
        better = dict(gain, small=dict(expected=1, before=0, after=1))
        self.assertTrue(accepts(gain, better, require_small=True))
        self.assertFalse(accepts(gain, dict(better, lostFrames=[0]), require_small=True))

    def test_small_patches_do_not_become_false_empty_examples(self):
        from review_parcels import mosaics, np
        tiny = dict(points=[[0,0],[.02,0],[.02,.02],[0,.02]])
        rgb = np.full((304,304,3), 30, dtype=np.uint8)
        self.assertEqual(list(mosaics([('train', rgb, None, [], [tiny])]*4)), [])
        self.assertEqual(len(list(mosaics([('train', rgb, None, [], [])]*4))), 4)
