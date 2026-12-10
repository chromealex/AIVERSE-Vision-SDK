from unittest import TestCase
from PIL import Image, ImageDraw

from retail_pose import RetailPose
from readiness import audit
from test_readiness import sample


class CompactGridTests(TestCase):
    def test_both_scans_cover_landscape_and_portrait_edges(self):
        for size in [(1280,720), (720,1280), (854,480)]:
            for compact, count in [(False,15), (True,8)]:
                with self.subTest(size=size, compact=compact):
                    model = RetailPose.__new__(RetailPose)
                    model.compact_grid = compact
                    model.estimate = lambda tile: [(1, {5:(0,0), 6:(tile.width-1,tile.height-1)})]
                    scans = list(model.grid_candidates(Image.new('RGB', size)))
                    self.assertEqual(len(scans), count)
                    covered = Image.new('L', size)
                    draw = ImageDraw.Draw(covered)
                    for _,points in scans:
                        draw.rectangle((points[5],points[6]), fill=1)
                    self.assertEqual(covered.getextrema(), (1,1))

    def test_grid_size_is_consistent_across_a_run(self):
        rows = list(sample().values())
        self.assertFalse(audit(rows)['compact_grid'])
        rows[0]['compact_grid'] = True
        with self.assertRaisesRegex(ValueError, 'Invalid compact'):
            audit(rows)
        for row in rows:
            row.update(small_poses=True, confirmed=0, grid_added=0)
            if 'reference' in row:
                row['prior_matches'] = row['tile_matches']
        with self.assertRaisesRegex(ValueError, 'Mixed compact'):
            audit(rows)
        for row in rows:
            row['compact_grid'] = True
        self.assertTrue(audit(rows)['compact_grid'])
        rows[-1]['compact_grid'] = 1
        with self.assertRaisesRegex(ValueError, 'Invalid compact'):
            audit(rows)
