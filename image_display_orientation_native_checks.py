"""Independent integer pixel mapping checks, explicitly selected in native CI."""
import unittest
from PIL import Image
from io import BytesIO
from image_display_orientation import display_pixels,normalized_png,display_review
from image_display_orientation_native import fixture

class OrientationNativeChecks(unittest.TestCase):
    def test_independent_pixel_mapping(self):
        for fmt in ("PNG","JPEG"):
            for o in range(1,9):
                with Image.open(BytesIO(fixture(fmt,o))) as im:
                    self.assertEqual(im.getexif().get(274),o)
                    w,h=im.size
                    baseline=im.convert("RGBA")
                    result=display_pixels(im)
                    self.assertEqual(result.size,(h,w) if o>=5 else (w,h))
                    for y in range(h):
                        for x in range(w):
                            mapped=((x,y),(w-1-x,y),(w-1-x,h-1-y),(x,h-1-y),
                                    (y,x),(h-1-y,x),(h-1-y,w-1-x),(y,w-1-x))[o-1]
                            self.assertEqual(result.getpixel(mapped),baseline.getpixel((x,y)))
                    self.assertEqual(display_review(im,normalized_png(im),"image/png")["normalized_matches"],True)
                    self.assertFalse(display_review(im,normalized_png(im),"image/jpeg")["display_matches"])
