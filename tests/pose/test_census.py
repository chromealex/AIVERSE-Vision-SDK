import json
from unittest import TestCase

from census import HERE, aggregate, classify


def pose(x):
    return {5: (x - 1, 0), 6: (x + 1, 2)}


class CensusTests(TestCase):
    def test_overlap_requires_reassignment(self):
        boxes = [[0, 0, 10, 4], [0, 0, 4, 4]]
        for order in (boxes, boxes[::-1]):
            self.assertEqual(classify(order, [], [pose(2), pose(8)])['matched'], 2)

    def test_duplicate_cannot_hide_inside_uncertain_region(self):
        result = classify([[0, 0, 5, 5]], [[2, 0, 10, 5]],
                          [pose(3), pose(3), pose(9), pose(12)])
        self.assertEqual(result, dict(reference=1, predicted=4, matched=1, missed=0,
                                      duplicates=1, uncertain=1, background=1))
        totals = aggregate([result, classify([[0, 0, 5, 5]], [], [])])
        self.assertEqual(totals['recall'], .5)
        self.assertEqual(totals['precisionCountingUncertainAsErrors'], .25)
        self.assertEqual(totals['precisionExcludingUncertain'], 1/3)

    def test_no_evidence_is_not_perfect_precision(self):
        self.assertIsNone(aggregate([classify([], [], [])])['precisionCountingUncertainAsErrors'])
        row = classify([], [[0, 0, 10, 10]], [pose(5)])
        self.assertIsNone(aggregate([row])['precisionExcludingUncertain'])

    def test_manifest(self):
        rows = json.loads((HERE / 'census.json').read_text())
        old = json.loads((HERE / 'video/pose-reference.json').read_text())
        joint_frames = {(r['clip'], r['frame']) for r in json.loads((HERE / 'reference.json').read_text())}
        keys = set()
        for row in rows:
            clip = row['clip']
            if clip == 'shop':
                w, h = 720, 1280
                t = row['frame']
                self.assertNotIn(str(t), old[clip])
                self.assertNotIn((clip, t), joint_frames)
            else:
                self.assertIn(clip, ('dock-1', 'dock-2'))
                w, h = 1280, 720
                t = row['second']
                self.assertEqual(t, 14)
            keys.add((clip, t))
            for l, top, r, b in row['people'] + row['uncertain']:
                self.assertTrue(0 <= l < r < w and 0 <= top < b < h)
        self.assertEqual(len(keys), len(rows))
        self.assertEqual(len(rows), 9)
        self.assertEqual(sum(len(row['people']) for row in rows), 27)
