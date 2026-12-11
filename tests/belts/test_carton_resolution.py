"""Preserve native classifier crop pixels when transferring a low-resolution mask."""
from unittest import TestCase
from unittest.mock import patch

import cv2
import numpy as np
import torch

from carton_masked_crops import crop_vectors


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
