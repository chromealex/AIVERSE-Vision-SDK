import unittest

import numpy as np

from tiled_parcels import SIDE, adjacent, candidates, combine


class TileTests(unittest.TestCase):
    def test_return_full_frame_pixels_and_drop_cut_edges(self):
        # The crop is the bottom right corner of the image. Only the right and
        # bottom edges belong to the actual frame.
        frame = dict(objects=[[0,0,20,20], [284,284,20,20]], maskRuns=[])
        for row in range(20):
            frame['maskRuns'].append([row*SIDE,20,1])
            frame['maskRuns'].append([(284+row)*SIDE+284,20,2])
        result = list(candidates(frame,96,96,208))
        self.assertEqual(len(result),1)
        box, pixels = result[0]
        self.assertEqual(box[0]+box[2],SIDE)
        self.assertEqual(box[1]+box[3],SIDE)
        self.assertEqual(pixels.max(),SIDE*SIDE-1)

    def test_distinct_owners_and_contact_without_row_wrap(self):
        original = dict(objects=[[303,0,1,1]], maskRuns=[[303,1,1]])
        box = [0,1,2,1]
        pixels = np.array([304,305])
        addition = [(box,pixels)]
        self.assertEqual(combine(original,addition,addition,require_neighbor=True),original)
        result = combine(original,addition+addition,addition)
        self.assertEqual(result['maskRuns'],[[303,1,1],[304,2,2]])
        self.assertEqual(combine(original,addition,[]),original)
        occupied = np.zeros(SIDE**2,bool)
        occupied[303] = True
        self.assertTrue(adjacent(np.array([606]),occupied))
