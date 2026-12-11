from unittest import TestCase

from readiness import audit
from test_readiness import sample


def detailed():
    rows = sample()
    for r in rows.values():
        r.update(small_poses=True, confirmed=0, grid_added=0, grid_ms=12)
        if 'reference' in r:
            ids = list(range(r['reference']))
            r.update(prior_matches=len(ids), matched_boxes=ids, prior_boxes=ids.copy())
    return rows


class FigureDetails(TestCase):
    def test_equal_totals_cannot_hide_a_lost_match(self):
        rows = detailed()
        rows['shop',6].update(prior_matches=2, tile_matches=2, grid_added=1,
                              prior_boxes=[0,1], matched_boxes=[0,2])
        report = audit(rows.values())
        self.assertFalse(report['checks']['gridPreservesMatches'])
        self.assertFalse(report['passedSampleChecks'])
        frame = next(f for f in report['figureDetails'] if f['clip']=='shop' and f['frame']==6)
        self.assertEqual((frame['lost'],frame['gained'],frame['missed']), ([1],[2],[1]))

    def test_figure_height_uses_reference_box_even_when_pose_is_missing(self):
        rows = detailed()
        rows['dock-1',3].update(tile_matches=2, matched_boxes=[0,2])
        heights = audit(rows.values())['figureHeightPx']['dock-1']
        self.assertEqual(heights['32to63'], {'reference':6, 'matched':6})
        self.assertEqual(heights['64plus'], {'reference':3, 'matched':2})

    def test_complete_mode_and_indices(self):
        for bad in ([0,0,1], [1,2,3], [0,True,2], [0,1], None):
            rows = detailed()
            rows['shop',6]['matched_boxes'] = bad
            with self.assertRaises(ValueError):
                audit(rows.values())
        rows = detailed()
        del rows['empty',3]['prior_boxes']
        with self.assertRaises(ValueError):
            audit(rows.values())

    def test_grid_duration_is_part_of_inference(self):
        rows = detailed()
        self.assertEqual(audit(rows.values())['total']['latency']['meanGridMs'],12)
        for bad in (False, -1, 55, float('nan')):
            rows['shop',6]['grid_ms'] = bad
            with self.assertRaises(ValueError):
                audit(rows.values())
        del rows['shop',6]['grid_ms']
        with self.assertRaises(ValueError):
            audit(rows.values())
