import unittest
import numpy as np
import torch
from train_carton_patch import detector, crop, proposals, overlap


class CartonPatchTests(unittest.TestCase):
    def test_detector_shape_and_finite_values(self):
        net = detector()
        with torch.no_grad():
            for n in (224,296):
                out = net(torch.zeros((1,3,n,n)))
                self.assertEqual(tuple(out.shape), (1,5,n//8,n//8))
                self.assertTrue(torch.isfinite(out).all())

    def test_suppression_and_border_crop(self):
        pred = np.zeros((5,28,28))
        pred[0] = -3
        pred[0,0,:2] = [.5,.4]
        pred[1,0,1] = -1
        box, = proposals(pred)
        self.assertEqual(tuple(box[:2]), (0,0))
        self.assertEqual(overlap(np.array([box]),box)[0],1)
        rgb = np.arange(304*304*3,dtype=np.uint8).reshape(304,304,3)
        patch = crop(rgb,box)
        self.assertEqual(patch.shape,(32,32,3))
        np.testing.assert_array_equal(patch[0,0],rgb[0,0])
