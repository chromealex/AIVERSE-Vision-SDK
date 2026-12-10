from unittest import TestCase
import json
from readiness import HERE, LENGTHS, audit


def sample():
    rows = {(k,i): dict(key=k, i=i, after=0, total_ms=50, render_ms=5)
            for k, length in LENGTHS.items() for i in range(length)}
    boxes = json.loads((HERE / 'video/pose-reference.json').read_text())
    for k, indices in boxes.items():
        for i, labels in indices.items():
            n = len(labels)
            rows[k,int(i)].update(reference=n, tile_matches=n, after=n)
    for r in json.loads((HERE / 'reference.json').read_text()):
        row = rows[r['clip'],r['frame']]
        row['after'] += 1
        stats = row.setdefault('tiles', dict(reference=0, correct=0, correct_at_5pct=0,
                                             missing=0, outside=0))
        for name in ('reference','correct','correct_at_5pct'):
            stats[name] += sum(map(len, r['points'].values()))
    return rows


class ReadinessChecks(TestCase):
    def test_unmatched_vs_known_empty(self):
        rows = sample()
        rows['shop',6]['after'] += 1
        rows['empty',12]['after'] = 2
        report = audit(rows.values())
        self.assertEqual(report['total']['unverified'], 1)
        self.assertEqual(report['total']['falseOnEmpty'], 2)
        self.assertEqual(report['total']['falseFrames'], 1)
        self.assertIsNone(report['precision'])
        self.assertFalse(report['passedSampleChecks'])

    def test_per_camera_gate(self):
        rows = sample()
        self.assertTrue(audit(rows.values())['passedSampleChecks'])
        rows['dock-1',3]['tile_matches'] -= 1
        report = audit(rows.values())
        self.assertGreater(report['total']['recall'], .90)
        self.assertFalse(report['checks']['figureRecall'])
        self.assertEqual(report['clips']['dock-1']['missed'], 1)

    def test_reject_incomplete_or_duplicate_frames(self):
        rows = list(sample().values())
        for invalid in [rows[:-1], rows+[rows[0]], rows[1:]+[rows[-1]]]:
            with self.assertRaises(ValueError):
                audit(invalid)

    def test_inconsistent_metrics(self):
        for field, value in [('tile_matches',4),('total_ms',float('nan')),('fraction',.25),('verify_moderate',True)]:
            rows = sample()
            rows['shop',6][field] = value
            with self.assertRaises(ValueError):
                audit(rows.values())
        rows = sample()
        rows['dock-1',6]['tiles']['missing'] = 1
        with self.assertRaises(ValueError):
            audit(rows.values())

    def test_slow_clip_cannot_hide_behind_mean(self):
        rows = sample()
        for i in range(18):
            rows['empty',i]['total_ms'] = 90
        report = audit(rows.values())
        self.assertGreater(report['total']['renderedFps'], 12)
        self.assertFalse(report['checks']['renderAtPlaybackRate'])
