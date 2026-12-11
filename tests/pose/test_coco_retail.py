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
        self.assertEqual(joints['shoulder'], dict(visible=3, on_matched_people=2, returned=2, hit=0))
        self.assertEqual(joints['elbow'], dict(visible=1, on_matched_people=1, returned=1, hit=1))
        self.assertEqual(heights['under_64'], dict(references=1, matched=0))
        self.assertEqual(heights['64_to_127'], dict(references=1, matched=1))

    def test_unpaired_locations_keep_overlaps_and_exclude_matched_poses(self):
        from collections import Counter
        refs = [dict(box=[0,0,10,20], visible={5:(5,10)})]
        poses = [{5:(5,10)}, {5:(8,10)}, {5:(20,10)}, {5:(40,10)}, {5:(60,10)}]
        locations = Counter()
        people, _, _ = assess(refs, poses, 1, ignored=[[7,0,25,20]], crowds=[[30,0,50,20]],
                              locations=locations)
        self.assertEqual(people['unpaired'], sum(locations.values()))
        self.assertEqual(dict(locations), {'eligible+no_visible_body_joint':1,
                         'no_visible_body_joint':1, 'crowd':1, 'outside_person_boxes':1})
