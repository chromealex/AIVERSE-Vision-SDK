"""Preserve native classifier crop pixels when transferring a low-resolution mask."""
from unittest import TestCase
from unittest.mock import Mock, patch

import cv2
import numpy as np
import torch

from carton_masked_crops import crop_vectors, neighbors_of_small, size_selector


class ResolutionTests(TestCase):
    def test_native_crops_match_full_mask_resize(self):
        rng = np.random.default_rng(42)
        image = rng.integers(256, size=(95, 137, 3), dtype=np.uint8)
        masks = [np.zeros((33, 48), bool) for _ in range(3)]
        masks[0][0, 0] = True
        masks[1][-4:, -6:] = True
        masks[2][4:18, 19:37] = rng.random((14, 18)) > .3
        enlarged = [cv2.resize(m.astype(np.uint8), (137, 95), interpolation=cv2.INTER_NEAREST_EXACT)
                    for m in masks]

        def capture(_, crops):
            return torch.from_numpy(np.stack(crops)).reshape(len(crops), -1).float()

        with patch('carton_masked_crops.features', side_effect=capture) as encoder:
            crop_vectors(None, image, enlarged, context=True)
            expected = [np.stack(call.args[1]) for call in encoder.call_args_list]
            encoder.reset_mock()
            crop_vectors(None, image, masks, context=True)
            for original, call in zip(expected, encoder.call_args_list, strict=True):
                np.testing.assert_array_equal(original, np.stack(call.args[1]))

    def test_mask_area_routing_and_order(self):
        for factor in (1, 2):
            size = 304 * factor
            masks = [np.zeros((size, size), bool) for _ in range(3)]
            masks[0][:32*factor, :32*factor] = True
            masks[1][:31*factor, :32*factor] = True
            with patch('carton_masked_crops.crop_selector') as factory:
                detail, shared = (Mock(side_effect=lambda image, items: items) for _ in range(2))
                factory.side_effect = [detail, shared]
                select = size_selector(None, {'shared': True}, {})
                result = select(None, masks)
                array_result = select(None, np.stack(masks))
                np.testing.assert_array_equal(np.stack(array_result), np.stack(masks[:2]))
                result = select(None, masks)
            self.assertEqual(list(map(id, result)), list(map(id, masks[:2])))
            self.assertEqual(list(map(id, detail.call_args.args[1])), [id(masks[1])])
            self.assertEqual(list(map(id, shared.call_args.args[1])), [id(masks[0])])

    def test_selects_adjacent_region_once_and_excludes_containing_region(self):
        def rectangle(y, x, height, width):
            mask = np.zeros((304, 304), bool)
            mask[y:y+height, x:x+width] = True
            return mask

        seeds = [rectangle(20, 10, 10, 10), rectangle(40, 10, 10, 10)]
        adjacent = rectangle(18, 20, 34, 34)
        containing = rectangle(18, 9, 40, 40)
        separate = rectangle(55, 20, 32, 32)
        oversized = rectangle(0, 20, 70, 70)
        masks = [containing, adjacent, separate, oversized]
        self.assertEqual(list(map(id, neighbors_of_small(seeds, masks))), [id(adjacent)])
        self.assertEqual(neighbors_of_small([], masks), [])
