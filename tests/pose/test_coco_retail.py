from unittest import TestCase

from coco_retail import assess


class RetailAccuracyTests(TestCase):
    def test_sides_partial_returns_and_missed_people(self):
        refs = [
            dict(box=[0,0,50,100], visible={5:(10,20), 6:(40,20), 7:(10,40)}),
            dict(box=[60,0,100,50], visible={5:(70,10)}),
        ]
        people, joints, heights = assess(refs, [{5:(40,20), 6:(10,20), 7:(10,40)}], 1)
        self.assertEqual((people['references'], people['matched'], people['unpaired']), (2,1,0))
        self.assertEqual(joints['shoulder'], dict(visible=3, returned=2, hit=0))
        self.assertEqual(joints['elbow'], dict(visible=1, returned=1, hit=1))
        self.assertEqual(heights['under_64'], dict(references=1, matched=0))
        self.assertEqual(heights['64_to_127'], dict(references=1, matched=1))
