import json
from pathlib import Path
from unittest import TestCase

from grasp_audit import audit, compare, match


class GraspTests(TestCase):
    def setUp(self):
        clips = json.loads(Path(__file__).with_name('grasp-reference.json').read_text())['clips']
        self.rows = [dict(image=f"{c['file']}#{k}", boxes=[b+[False] for b in v])
                     for c in clips for k, v in c['frames'].items()]

    def test_complete_replay_and_strict_order(self):
        report = audit(self.rows)
        self.assertEqual((report['reference'], report['handled'], report['missed']), (42, 12, []))
        for bad in (self.rows[:-1], self.rows[::-1], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                audit(bad)

    def test_same_total_does_not_hide_loss(self):
        self.rows[0]['boxes'].pop()
        before = audit(self.rows)
        self.setUp()
        self.rows[1]['boxes'].pop(0)
        after = audit(self.rows)
        self.assertEqual(after['handledMissed'], 1)
        self.assertFalse(compare(before, after)['regressionFree'])

    def test_duplicate_and_invalid_extent(self):
        box = [0, 0, 20, 20]
        self.assertEqual(match([box], [box, box]), ({0}, [box]))
        with self.assertRaises(ValueError):
            match([box], [[300, 10, 5, 5]])

    def test_extra_at_another_time(self):
        self.rows[1]['boxes'].append([0, 0, 10, 10])
        before = audit(self.rows)
        self.rows[0]['boxes'].append(self.rows[1]['boxes'].pop())
        self.assertFalse(compare(before, audit(self.rows))['regressionFree'])
