from io import BytesIO
import unittest

from image_part_pixels import review, png_bytes

try:
    from PIL import Image
except ImportError:
    Image = None
try:
    import google.genai
    from google.genai import types
except ImportError:
    types = None


def fixture(mode):
    if mode == "P":
        im = Image.new("P", (4, 4))
        im.putpalette([255, 0, 0, 0, 0, 255] + [0]*762)
        im.putdata([0, 1]*8)
        im.info["transparency"] = bytes([0, 155])
        return im
    im = Image.new("RGBA", (4, 4))
    im.putdata([(x*61, y*67, (x+y)*37, (x+y)*42) for y in range(4) for x in range(4)])
    return im.convert(mode)


@unittest.skipUnless(Image is not None, "requires Pillow")
class PixelTests(unittest.TestCase):
    def test_exact_png_and_distinct_controls(self):
        for mode in ("RGB", "RGBA", "LA", "P", "L", "1"):
            with self.subTest(mode=mode):
                im = fixture(mode)
                data = png_bytes(im)
                self.assertTrue(review(im, data, "image/png")["matched"])
                self.assertEqual(review(im, data, "image/jpeg")["differences"], ["mime_type"])
                resized = im.resize((2,2))
                self.assertIn("dimensions", review(im, png_bytes(resized), "image/png")["differences"])
        rgba = fixture("RGBA")
        flattened = rgba.convert("RGB")
        self.assertEqual(review(rgba, png_bytes(flattened), "image/png")["differences"], ["rgba_samples", "alpha_samples"])


    def test_large_stripe_digests_and_png_match_independent_full_raster(self):
        from hashlib import sha256
        from image_part_pixels import pixels
        for mode in ("RGB","RGBA","LA","P","L","1"):
            im=fixture(mode).resize((1025,513),Image.Resampling.NEAREST)
            rgba=im.convert("RGBA")
            expected=(im.size,sha256(rgba.tobytes()).hexdigest(),
                      sha256(rgba.getchannel("A").tobytes()).hexdigest())
            self.assertEqual(pixels(im),expected)
            data=png_bytes(im)
            with Image.open(BytesIO(data)) as received:
                self.assertEqual(received.tobytes(),rgba.tobytes())
            self.assertTrue(review(im,data,"image/png")["matched"])
        # The wide one-row stripe must not lose the trailing pixel or
        # change the order of the second row.
        wide=Image.new("RGBA",(262145,2),(12,34,56,78))
        wide.putpixel((262144,0),(17,18,19,20))
        wide.putpixel((0,1),(21,22,23,24))
        self.assertEqual(pixels(wide),(wide.size,sha256(wide.tobytes()).hexdigest(),
                         sha256(wide.getchannel("A").tobytes()).hexdigest()))


@unittest.skipUnless(Image is not None and types is not None, "requires Pillow and Gemini SDK")
class GeminiImageTests(unittest.TestCase):
    def test_native_in_memory_part_and_explicit_lossless_delivery(self):
        rows = []
        for mode in ("RGB", "RGBA", "LA", "P", "L", "1"):
            im = fixture(mode)
            try:
                blob = types.Part(im).inline_data
            except OSError:
                rows.append((mode, "encoding_error", False))
            else:
                result = review(im, blob.data, blob.mime_type)
                rows.append((mode, blob.mime_type, result["matched"]))
            fixed = types.Part.from_bytes(data=png_bytes(im), mime_type="image/png").inline_data
            self.assertTrue(review(im, fixed.data, fixed.mime_type)["matched"])
        self.assertEqual(rows, [
            ("RGB","image/jpeg",False), ("RGBA","encoding_error",False),
            ("LA","encoding_error",False), ("P","encoding_error",False),
            ("L","image/jpeg",False), ("1","image/jpeg",False),
        ])
        encoded = BytesIO()
        fixture("RGBA").save(encoded,format="PNG")
        with Image.open(BytesIO(encoded.getvalue())) as src:
            crop = src.crop((1,1,4,4))
            with self.assertRaises(OSError):
                types.Part(crop)
            blob = types.Part.from_bytes(data=png_bytes(crop),mime_type="image/png").inline_data
            self.assertTrue(review(crop,blob.data,blob.mime_type)["matched"])
