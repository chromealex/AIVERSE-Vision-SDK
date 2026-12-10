import unittest
import torch

from dual import reduce_frame, restore_scale, retry_reduced


class ReducedTests(unittest.TestCase):
    def test_padding_and_inverse_coordinates(self):
        image = torch.full((1, 3, 304, 304), 30, dtype=torch.uint8)
        for side, margin, box in [(152, 76, [116,116,40,40]), (190, 57, [107,107,50,50])]:
            result = reduce_frame(image, side)
            expected = torch.full_like(image, 114)
            expected[:, :, margin:-margin, margin:-margin] = 30
            self.assertTrue(torch.equal(result, expected))
            self.assertEqual(restore_scale([box], side), [[80,80,80,80]])
            self.assertEqual(restore_scale([[margin+1, 100, 30, 40]], side), [])

    def test_only_empty_rows_and_only_confirmed_boxes(self):
        batch = torch.zeros((4,3,304,304), dtype=torch.uint8)
        batch[:,0,0:,0:] = torch.arange(4).reshape(4,1,1)
        base = [[], [[0,0,20,20]], [], []]
        calls = []
        def detect(data):
            calls.append(data[:,0,152,152].tolist())
            if len(calls)==1:
                return [[], [[116,116,40,40]]*2, [[116,116,40,40]]]
            return [[[107,107,50,50]], [[152,152,50,50]]]
        result = retry_reduced(batch, base, detect)
        self.assertEqual(calls, [[0,2,3],[2,3]])
        self.assertEqual(result, [[], base[1], [[80,80,80,80]], []])
        self.assertEqual(base[2], [])
        self.assertIs(retry_reduced(batch, base, lambda x:[[] for _ in x]), base)
        self.assertEqual(retry_reduced(batch[1:2], base[1:2], None), base[1:2])

    def test_truncated_batch_is_an_error(self):
        with self.assertRaises(ValueError):
            retry_reduced(torch.zeros((2,3,304,304), dtype=torch.uint8), [[],[]], lambda data:[[]])
