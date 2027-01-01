"""Explicit orientation-normalized static image Parts; no model call or metadata-preservation claim."""
from io import BytesIO
from image_part_pixels import _validate_image,png_bytes,review,FORMATS,MAX_BYTES

def display_pixels(image):
    from PIL import ImageOps
    _validate_image(image)
    # Explicitly restrict semantics to ordinary 1..8 EXIF orientation.
    orientation=image.getexif().get(274,1)
    if type(orientation) is not int or not 1<=orientation<=8:
        raise ValueError("unsupported orientation")
    oriented=ImageOps.exif_transpose(image).convert("RGBA")
    oriented.info.clear()
    return oriented

def normalized_png(image):
    return png_bytes(display_pixels(image))

def display_review(approved,blob,mime):
    from PIL import Image
    if type(blob) is not bytes or not 0<len(blob)<=MAX_BYTES:
        raise ValueError("bounded static image bytes")
    intended=display_pixels(approved)
    with Image.open(BytesIO(blob),formats=list(FORMATS)) as actual:
        declared=FORMATS[actual.format]
        orientation=actual.getexif().get(274,1)
        physical=review(intended,blob,mime)
        visible=display_pixels(actual)
        # Decode and compare actual transformed RGBA samples.
        visible_report=review(intended,png_bytes(visible),"image/png")
    return {"display_matches":visible_report["matched"] and declared==mime,
            "normalized_matches":physical["matched"] and orientation==1,
            "orientation":orientation,"display_differences":visible_report["differences"],
            "physical_differences":physical["differences"]}
