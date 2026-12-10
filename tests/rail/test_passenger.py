import unittest
from passenger import panels


class CaptionTests(unittest.TestCase):
    def test_fragment_does_not_get_second_caption(self):
        full, window = [10, 10, 510, 100], [100, 25, 300, 75]
        for inputs in ([full, window], [window, full], [full, full]):
            self.assertEqual(panels(inputs), [full])

    def test_parallel_trains_and_empty_scene(self):
        rows = [[0, 0, 300, 90], [0, 75, 300, 165]]
        self.assertEqual(panels(rows), rows)
        self.assertEqual(panels([]), [])

    def test_invalid_box(self):
        with self.assertRaises(ValueError):
            panels([[1, 2, 1, 5]])
