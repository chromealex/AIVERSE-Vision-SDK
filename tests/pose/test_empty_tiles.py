from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase
from unittest.mock import Mock

import numpy as np
from PIL import Image

from readiness import audit
from retail_pose import EmptyTiles, RetailPose
from test_readiness import sample


class EmptyTileTests(TestCase):
    def test_skip_once_then_rescan_and_do_not_cache_poses(self):
        image = Image.new('RGB', (1280, 720))
        model = RetailPose.__new__(RetailPose)
        model.empty_tiles = EmptyTiles()
        model.compact_grid = True
        model._scan = Mock(return_value=([], True))
        with ThreadPoolExecutor(2) as pool:
            model.grid_pool = pool
            for expected in [0, 8, 0, 8]:
                self.assertEqual(list(model.grid_candidates(image)), [])
                self.assertEqual(model.empty_tiles.skipped, expected)
            self.assertEqual(model._scan.call_count, 16)
            model._scan.return_value = ([(.8, {5: (1, 2)})], False)
            for _ in range(2):
                self.assertEqual(len(list(model.grid_candidates(image))), 8)
                self.assertEqual(model.empty_tiles.skipped, 0)

    def test_changes_at_far_edge_and_size_changes_force_scan(self):
        for changed in [Image.new('RGB', (23, 24), 'white'), Image.new('RGB', (24, 24), 'white')]:
            cache = EmptyTiles()
            cache.select([(0, 0, Image.new('RGB', (24, 24), 'white'))])
            cache.remember(0, 0)
            if changed.width == 24:
                changed.paste((0, 255, 255), (18, 18, 24, 24))
            self.assertEqual(len(cache.select([(0, 0, changed)])), 1)

    def test_weak_person_evidence_prevents_reuse(self):
        model = RetailPose.__new__(RetailPose)
        model.detector = Mock()
        model.detector.run.return_value = (np.array([[[0, 0, 32, 32, .25]]]), np.array([[0]]))
        self.assertEqual(model._scan(Image.new('RGB', (64, 64))), ([], False))

    def test_reject_invalid_or_inconsistent_logs(self):
        rows = list(sample().values())
        for row in rows:
            row.update(small_poses=True, confirmed=0, grid_added=0, skipped_empty_tiles=0)
            if 'reference' in row:
                row['prior_matches'] = row['tile_matches']
        self.assertTrue(audit(rows)['reuse_empty_tiles'])
        first = next(row for row in rows if row['i'] == 0)
        for count in (1, 16, -1, True):
            first['skipped_empty_tiles'] = count
            with self.assertRaises(ValueError):
                audit(rows)
        del first['skipped_empty_tiles']
        with self.assertRaisesRegex(ValueError, 'Mixed empty'):
            audit(rows)
