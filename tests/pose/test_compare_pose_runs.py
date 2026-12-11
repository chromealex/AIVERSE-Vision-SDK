import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from compare_pose_runs import compare
from readiness import LENGTHS, audit_folder
from test_figure_details import detailed
from test_readiness import sample


class RunComparison(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def save(self, name, rows, slow=None):
        path = self.root/name
        path.mkdir()
        (path/'frames.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows.values()))
        clips = {k:n/(10 if k == slow else 15) for k,n in LENGTHS.items()}
        timing = dict(clips=clips, wall=1+sum(clips.values()), startup=1)
        (path/'timing.json').write_text(json.dumps(timing))
        return path

    def test_equal_counts_do_not_hide_lost_annotation(self):
        a,b = detailed(),detailed()
        for rows,indices in [(a,[0,1]),(b,[1,2])]:
            rows['shop',6].update(after=2,tile_matches=2,prior_matches=2,
                                  prior_boxes=indices,matched_boxes=indices)
        result = compare(self.save('a',a),self.save('b',b))
        self.assertEqual(result['regressions'],[['shop',6]])
        self.assertEqual(result['changes'][0]['lost'],[0])
        self.assertEqual(result['changes'][0]['gained'],[2])

    def test_slower_clip_fails_despite_fast_average(self):
        a = self.save('a',detailed())
        b = self.save('b',detailed(),'dock-1')
        r = compare(a,b)
        self.assertGreater(r['wallFps'][1],12)
        self.assertTrue(r['preservesMeasuredQuality'])
        self.assertFalse(r['everyClipAtPlaybackRate'])
        self.assertFalse(r['sampleChecks']['exportAtPlaybackRate'])
        self.assertFalse(audit_folder(b,write=False)[1]['passedSampleChecks'])
        self.assertTrue(audit_folder(a,write=False)[1]['passedSampleChecks'])

    def test_empty_and_partial_annotations(self):
        b = detailed()
        b['empty',2]['after'] += 1
        b['shop',6]['after'] += 1
        b['dock-1',0]['after'] += 1
        r = compare(self.save('a',detailed()),self.save('b',b))
        self.assertEqual(r['regressions'],[['empty',2],['shop',6]])
        self.assertFalse(r['changes'][0]['annotated'])
        self.assertFalse(r['preservesMeasuredQuality'])

    def test_missing_joint_is_reported(self):
        b = detailed()
        row = next(r for r in b.values() if 'tiles' in r)
        for k in ('correct','correct_at_5pct'):
            row['tiles'][k] -= 1
        row['tiles']['missing'] += 1
        r = compare(self.save('a',detailed()),self.save('b',b))
        self.assertIn('moreMissingJoints',r['changes'][0]['regressions'])

    def test_needs_timings_and_per_frame_matches(self):
        a = self.save('a',detailed())
        b = self.save('b',sample())
        with self.assertRaisesRegex(ValueError,'frame-local'):
            compare(a,b)
        (a/'timing.json').unlink()
        report = audit_folder(a,write=False)[1]
        self.assertIsNone(report['checks']['exportAtPlaybackRate'])
        self.assertFalse(report['passedSampleChecks'])
        with self.assertRaisesRegex(ValueError,'timings'):
            compare(a,a)
