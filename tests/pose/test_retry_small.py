from unittest import TestCase
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from readiness import audit
from retail_pose import RetailPose, upright_retry
from test_readiness import sample


class RetryTests(TestCase):
    def setUp(self):
        self.body = {j:(20+(j%2)*6,y) for j,y in
                     zip((5,6,11,12,13,14,15,16),(10,10,24,24,34,34,45,45))}

    def test_require_lower_body_at_both_scales(self):
        q = self.body
        self.assertTrue(upright_retry(q,q,60))
        self.assertFalse(upright_retry(q,{j:p for j,p in q.items() if j<15},60))
        self.assertFalse(upright_retry(q | {13:(20,20)},q,60))
        self.assertFalse(upright_retry(q,{j:(x+20,y) for j,(x,y) in q.items()},60))
        self.assertFalse(upright_retry({j:p for j,p in q.items() if j!=15},q,60))

    def test_only_small_rejections_retry_and_original_wins(self):
        image = Image.new('RGB',(640,640))
        model = RetailPose.__new__(RetailPose)
        model.detector = Mock()
        model.detector.run.return_value = (np.array([[[40,40,60,80,.8]]]),np.array([[0]]))
        model.pose = Mock()
        model.pose.run.return_value = ([None],[None])
        with patch('retail_pose.joints',return_value={}):
            self.assertEqual(model.estimate(image),[])
        model.retry_small = True
        with patch('retail_pose.joints',side_effect=[{},self.body,self.body]):
            retry, = model.estimate(image)
        self.assertLess(retry[0],0)
        first = {j:(x+1,y) for j,(x,y) in self.body.items()}
        self.assertEqual(model.merge_grid([], [retry,(.5,first)]),[first])
        model.detector.run.return_value[0][0,0,3] = 160
        with patch('retail_pose.joints',side_effect=[{}]):
            self.assertEqual(model.estimate(image),[])

    def test_mixed_or_unbacked_retry_cannot_pass_audit(self):
        rows = list(sample().values())
        self.assertFalse(audit(rows)['retry_small'])
        rows[0]['retry_small'] = True
        with self.assertRaisesRegex(ValueError,'Invalid small pose retry'):
            audit(rows)
        for row in rows:
            row.update(small_poses=True, confirmed=0, grid_added=0)
            if 'reference' in row:
                row['prior_matches'] = row['tile_matches']
        with self.assertRaisesRegex(ValueError,'Mixed small pose retry'):
            audit(rows)
        for row in rows:
            row['retry_small'] = True
        self.assertTrue(audit(rows)['retry_small'])
