import unittest
from neighbours import recover


class ConveyorChecks(unittest.TestCase):
    def setUp(self):
        self.base = [100, 50, 30, 60]
        self.extra = [104, 115, 24, 42]
        self.detections = [(self.base, .62), (self.extra, .42)] * 2
        self.verified = [(self.base, .71), (self.extra, .69)] * 2

    def evaluate(self):
        return recover([self.base], 2, self.detections, self.verified)

    def test_stationary_pair_needs_no_frame_history(self):
        self.assertEqual(self.evaluate(), [self.base, self.extra])

    def test_weak_machine_component_cannot_seed_a_neighbour(self):
        for i in [0, 2]:
            with self.subTest(head=i):
                self.detections[i] = (self.base, .44)
                self.assertEqual(self.evaluate(), [self.base])
                self.detections[i] = (self.base, .62)
                self.verified[i] = (self.base, .59)
                self.assertEqual(self.evaluate(), [self.base])
                self.verified[i] = (self.base, .71)

    def test_no_extension_from_other_unrelated_parcels(self):
        self.detections[0] = ([0, 0, 30, 60], .71)
        self.assertEqual(self.evaluate(), [self.base])
