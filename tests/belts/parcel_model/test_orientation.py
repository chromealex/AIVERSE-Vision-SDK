import unittest
import torch
from dual import orientation_consensus, retry_empty


class OrientationTests(unittest.TestCase):
    def test_inversion_and_duplicates(self):
        a = [7, 45, 50, 80]
        b = [247, 45, 50, 80]
        self.assertEqual(orientation_consensus([a, a], [b, b]), [[45, 7, 80, 50]])
        self.assertEqual(orientation_consensus([a], [a]), [])
        self.assertEqual(orientation_consensus([a], []), [])
        self.assertEqual(orientation_consensus([[0, 0, 10, 8]], [[294, 0, 10, 8]]),
                         [[0, 0, 8, 10]])

    def test_skip_populated_rows_and_unconfirmed_views(self):
        image = torch.arange(3*304*304).reshape(3, 1, 304, 304)
        base = [[], [[0, 0, 5, 6]], []]
        calls = []
        def detect(batch):
            calls.append(batch)
            return [[], [[7,45,50,80]]] if len(calls)==1 else [[[247,45,50,80]]]
        result = retry_empty(image, base, detect)
        self.assertEqual(result, [[], base[1], [[45,7,80,50]]])
        self.assertEqual(base[2], [])
        self.assertTrue(torch.equal(calls[0], image[[0,2]].transpose(2,3)))
        self.assertTrue(torch.equal(calls[1], torch.rot90(image[[2]], -1, (2,3))))
        self.assertEqual(retry_empty(image[1:2], base[1:2], None), base[1:2])
        self.assertEqual(retry_empty(image[:1], [[]], lambda _: [[]]), [[]])
