from unittest import TestCase
from reflected_parcels import merge


class ReflectedParcelTest(TestCase):
    def test_reflection_edges_and_owner_confirmation(self):
        empty = dict(objects=[], maskRuns=[])
        horizontal = dict(objects=[[302,0,2,1]], maskRuns=[[302,2,1]])
        vertical = dict(objects=[[0,303,2,1]], maskRuns=[[303*304,2,1]])
        expected = dict(objects=[[0,0,2,1]], maskRuns=[[0,2,1]])
        self.assertEqual(merge(empty, horizontal), expected)
        self.assertEqual(merge(empty, horizontal, vertical), expected)
        self.assertEqual(merge(empty, horizontal, empty), empty)
        self.assertEqual(merge(expected, horizontal, vertical), expected)

    def test_two_partial_witnesses_cannot_confirm_one_mask(self):
        empty = dict(objects=[], maskRuns=[])
        horizontal = dict(objects=[[300,0,4,1]], maskRuns=[[300,4,1]])
        vertical = dict(objects=[[0,303,2,1],[2,303,2,1]],
                        maskRuns=[[303*304,2,1],[303*304+2,2,2]])
        self.assertEqual(merge(empty, horizontal, vertical), empty)
