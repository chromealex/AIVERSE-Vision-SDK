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

    def test_joint_evidence_reports_camera_without_joint_labels(self):
        report = audit(sample().values())
        self.assertTrue(report['checks']['jointAccuracy'])
        self.assertEqual(report['jointEvidence']['dock-2'],
                         dict(annotatedFrames=0, visiblePoints=0, correctPoints=0))
        self.assertEqual(report['jointEvidence']['dock-1']['visiblePoints'], 6)
        self.assertNotIn('empty', report['jointEvidence'])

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

    def test_multiple_poses_do_not_guarantee_group_coverage(self):
        rows = sample()
        rows['shop',6].update(after=3, tile_matches=2)
        rows['dock-2',3].update(after=0, tile_matches=0)
        report = audit(rows.values())
        total = report['total']
        self.assertEqual(total['groupFrames'], 15)
        self.assertEqual(total['groupComplete'], 13)
        self.assertEqual(total['groupPartial'], 1)
        self.assertEqual(total['groupNone'], 1)
        self.assertEqual(total['groupCoverage'], 13/15)
        self.assertEqual(report['clips']['shop']['groupCoverage'], 5/6)
        self.assertEqual(report['groupSizes']['3']['groupPartial'], 1)
        self.assertEqual(report['groupSizes']['4']['groupNone'], 1)
        self.assertEqual(total['unverified'], 1)

    def test_empty_and_joint_annotations_do_not_inflate_group_totals(self):
        rows = sample()
        rows['empty',3]['after'] = 3
        rows['shop',8]['after'] = 5
        report = audit(rows.values())
        self.assertIsNone(report['clips']['empty']['groupCoverage'])
        self.assertEqual(report['clips']['empty']['groupFrames'], 0)
        self.assertEqual(report['total']['groupFrames'], 15)
        self.assertEqual({k:v['groupFrames'] for k,v in report['groupSizes'].items()},
                         {'2':3, '3':9, '4':3})
        self.assertEqual(report['total']['groupComplete'], 15)
        self.assertFalse(report['checks']['emptyControl'])

class MirrorModeChecks(TestCase):
    def test_consistent_mode(self):
        rows=sample()
        self.assertFalse(audit(rows.values())['mirror_check'])
        for row in rows.values():
            row['mirror_check']=True
        self.assertTrue(audit(rows.values())['mirror_check'])
        for value in (False, 1, None):
            rows['shop',1]['mirror_check']=value
            with self.assertRaises(ValueError):
                audit(rows.values())
