import unittest

from prepare_tile_training import training_images


class TileTrainingSplit(unittest.TestCase):
    def test_derivatives_and_shared_sources_do_not_leak_into_training(self):
        names = ['images/train/a.rf.2.jpg', 'images/train/a.rf.1.jpg',
                 'images/train/b.rf.1.jpg', 'images/test/b.rf.5.jpg',
                 'images/train/c.rf.1.jpg', 'images/val/c.rf.2.jpg',
                 'labels/train/d.rf.1.txt']
        self.assertEqual(training_images(names), ['images/train/a.rf.1.jpg'])
        with self.assertRaises(ValueError):
            training_images(names[2:])
