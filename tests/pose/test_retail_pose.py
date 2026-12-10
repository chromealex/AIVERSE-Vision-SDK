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
