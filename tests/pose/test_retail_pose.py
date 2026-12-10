from tempfile import NamedTemporaryFile
from unittest import TestCase
from unittest.mock import Mock
import numpy as np
from PIL import Image
from retail_pose import RetailPose, crop, joints, session, DETECTOR


class RetailTests(TestCase):
    def test_digest_before_unzip(self):
        with NamedTemporaryFile() as out:
            with self.assertRaisesRegex(ValueError, 'Unexpected model'):
                session(out.name, DETECTOR)

    def test_no_faces_or_outside_points_and_require_torso(self):
        x, y = np.eye(17, 384), np.eye(17, 512)
        self.assertEqual(set(joints(x,y,(0,0,2),(16,20))),set(range(5,16)))
        y[6] *= .2
        self.assertFalse(joints(x,y,(0,0,2),(16,20)))

    def test_automatic_crops_and_batch_tail(self):
        image = Image.new('RGB',(640,480))
        tensor,(x,y,scale) = crop(image,(20,30,80,150))
        self.assertEqual(tensor.shape,(3,256,192))
        self.assertEqual((x+96*scale,y+128*scale),(50,90))
        model = RetailPose.__new__(RetailPose)
        model.detector = Mock()
        model.detector.run.return_value = (np.array([[[100,100,200,230,.8]]*10+
            [[10,10,20,20,.1],[0,0,2,2,.8]]]),np.array([[0]*9+[1,0,0]]))
        model.pose = Mock()
        def infer(_, feed):
            n = len(feed['input'])
            return [np.tile(np.eye(17,width),(n,1,1)) for width in (384,512)]
        model.pose.run.side_effect = infer
        self.assertEqual(len(model.estimate(image)),9)
        self.assertEqual([len(c.args[1]['input']) for c in model.pose.run.call_args_list],[8,1])

    def test_preserve_original_and_reject_duplicates(self):
        a,b = [{j:(offset+j*2,j*6) for j in range(5,17)} for offset in (10,200)]
        model = RetailPose.__new__(RetailPose)
        model.estimate = Mock(return_value=[(.8,a),(.7,b),(.9,b)])
        self.assertEqual(model.supplement(None,[a]),[a,b])

    def test_grid_projects_local_coordinates_across_the_whole_frame(self):
        image = Image.new('RGB',(320,180))
        model = RetailPose.__new__(RetailPose)
        model.estimate = Mock(return_value=[(.8,{5:(0,0),6:(79,79)})])
        proposals = list(model.grid_candidates(image))
        self.assertEqual(proposals[0][1][5],(0,0))
        self.assertEqual(proposals[-1][1][6],(319,179))
        covered = np.zeros((180,320),bool)
        for _,pose in proposals:
            x,y = pose[5]
            covered[y:y+80,x:x+80] = True
        self.assertTrue(covered.all())

    def test_grid_merges_overlaps_without_removing_existing_skeletons(self):
        a,b = [{j:(offset+j*2,j*6) for j in range(5,17)} for offset in (10,200)]
        model = RetailPose.__new__(RetailPose)
        model.grid_candidates = Mock(return_value=iter([(.8,a),(.7,b),(.9,b)]))
        original=[a]
        self.assertEqual(model.supplement(None,original,grid=True),[a,b])
        self.assertEqual(original,[a])

    def test_grid_is_not_adjacent_evidence_for_next_frame(self):
        from tile_review import confirmed_frames
        from test_small_poses import body
        supplement = Mock()
        supplement.supplement.side_effect = [[body()],[]]
        source = [(None,[],None,dict(total_ms=1),[(0,.6,body())],[]) for _ in range(2)]
        results=list(confirmed_frames(source,supplement))
        self.assertEqual([r[3]['confirmed'] for r in results],[0,0])
        self.assertEqual([r[3]['grid_added'] for r in results],[1,0])
        self.assertEqual(supplement.supplement.call_args.args[1],[])

    def test_grid_audit_requires_consistent_counts_and_complete_mode(self):
        from readiness import audit
        from test_readiness import sample
        rows=sample()
        for row in rows.values():
            row.update(small_poses=True,confirmed=0,grid_added=0)
            if 'reference' in row:
                row['prior_matches']=row['tile_matches']
        row=rows['dock-1',3]
        row['prior_matches']-=1
        row['grid_added']=1
        report=audit(rows.values())
        self.assertEqual(report['total']['matched']-report['total']['priorMatched'],1)
        self.assertTrue(report['retail_grid'])
        for bad in [True,-1,0,100]:
            row['grid_added']=bad
            with self.assertRaises(ValueError):
                audit(rows.values())
        row['grid_added']=1
        del rows['empty',0]['grid_added']
        with self.assertRaises(ValueError):
            audit(rows.values())
