import io
import unittest
import numpy as np
from PIL import Image
from open_boxes import checked, mask_data, fit


class OpenBoxTests(unittest.TestCase):
    def test_preserve_disconnected_parts_and_holes(self):
        image = Image.new('L', (304,304))
        image.paste(255, (1,0,4,3))
        image.putpixel((2,1),0)
        image.putpixel((9,0),255)
        out = io.BytesIO()
        image.save(out,format='PNG')
        bounds, bits = mask_data(out.getvalue())
        self.assertEqual(bounds,[1,0,9,3])
        self.assertEqual(bits[:2],bytes([14,2]))
        raw = np.unpackbits(np.frombuffer(bits,dtype=np.uint8),bitorder='little')
        np.testing.assert_array_equal(raw.reshape(304,304),np.asarray(image)>0)

    def test_mask_and_image_margins(self):
        for size in (304,152,76):
            rgb = fit(Image.new('RGB',(90,40),'white'),size)
            mask = fit(Image.new('L',(90,40),255),size,mask=True)
            np.testing.assert_array_equal(np.asarray(rgb)[:,:,0]==255,np.asarray(mask)>0)
        with self.assertRaises(ValueError):
            checked(b'wrong','abc')
