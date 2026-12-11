import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from paired_speed import summarize
from readiness import LENGTHS
from test_figure_details import detailed


class PairedSpeed(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = [Path(tmp.name)/str(i) for i in range(4)]
        self.pairs = [self.paths[:2], self.paths[2:]]
        for i, folder in enumerate(self.paths):
            folder.mkdir()
            rows = detailed()
            if i == 3:
                rows['shop', 0]['badges'] = [[0, 0, 1, 1]]
            (folder/'frames.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows.values()))
            clips = {k:n/(10 if k == 'empty' and i == 3 else 15) for k,n in LENGTHS.items()}
            (folder/'timing.json').write_text(json.dumps(dict(
                clips=clips, wall=1+sum(clips.values()), startup=1)))

    def test_requires_distinct_pairs(self):
        with self.assertRaises(ValueError):
            summarize(self.pairs[:1])
        with self.assertRaises(ValueError):
            summarize([self.pairs[0]]*2)

    @patch('render_comparison.compare_videos', return_value=dict(identicalPixels=True, clips={}))
    def test_weights_frames_and_checks_every_pair(self, video):
        report = summarize(self.pairs)
        self.assertEqual(video.call_count, 2)
        self.assertFalse(report['reachesPlaybackRate'])
        self.assertFalse(report['unchangedInEveryPair'])
        self.assertEqual(report['runs'][1]['changedEvidence'], [['shop', 0]])
        rates = report['excludingStartupFps']
        self.assertFalse(rates['fasterInEveryPair'])
        self.assertAlmostEqual(rates['pairs'][1][1], 157/(139/15+18/10))
        self.assertAlmostEqual(rates['pairs'][0][0], 15)
