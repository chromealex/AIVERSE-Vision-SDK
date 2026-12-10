import unittest
from unittest.mock import Mock
import numpy as np
from PIL import Image
from fast import FastAttributes
from train_attributes import split

class Tests(unittest.TestCase):
    def test_stratified_holdout(self):
        y=np.repeat(np.arange(11),50)
        keep=split(y,.2)
        np.testing.assert_array_equal(np.bincount(y[keep]),np.full(11,10))
        np.testing.assert_array_equal(keep,split(y,.2))

    def test_abstain_without_running_models(self):
        runner=FastAttributes.__new__(FastAttributes)
        runner.screen=Mock(side_effect=AssertionError)
        im=Image.new('RGB',(100,100))
        self.assertEqual(runner.predict(im,[]),[])
        for result in runner.predict(im,[[0,0,20,20],[-1,0,80,80],[80,40,40,30],[1,1,101,90]]):
            self.assertEqual(result['model']['label'],'Unknown')
            self.assertEqual(result['color']['label'],'Unknown')

    def test_foreign_types(self):
        runner=FastAttributes.__new__(FastAttributes)
        runner.screen=lambda patches,refs:[False]*len(patches)
        self.assertEqual(runner.predict(Image.new('RGB',(160,160)),[[5,5,120,120]])[0]['model']['label'],'Unknown')

if __name__=='__main__':unittest.main()
