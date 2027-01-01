"""Offline synthetic EXIF orientation checks on actual SDK Part constructors."""
import json
from io import BytesIO
from PIL import Image
import google.genai
from google.genai import types
from image_part_pixels import png_bytes
from image_display_orientation import display_review,normalized_png

def fixture(fmt,orientation):
    im=Image.new("RGB",(7,5))
    im.putdata([(i*31%256,i*57%256,i*89%256) for i in range(35)])
    exif=Image.Exif();exif[274]=orientation
    b=BytesIO();im.save(b,format=fmt,exif=exif,**({"quality":100,"subsampling":0} if fmt=="JPEG" else {}))
    return b.getvalue()

def run():
    rows=[]
    for fmt in ("PNG","JPEG"):
        for ori in range(1,9):
            raw=fixture(fmt,ori)
            with Image.open(BytesIO(raw)) as approved:
                for mode in ("implicit","explicit-raw-png","explicit-normalized-png"):
                    part=(types.Part(approved) if mode=="implicit" else
                        types.Part.from_bytes(data=png_bytes(approved) if mode=="explicit-raw-png" else normalized_png(approved),mime_type="image/png"))
                    blob=part.inline_data
                    rows.append({"format":fmt,"source_orientation":ori,"mode":mode,
                                 "mime":blob.mime_type,**display_review(approved,blob.data,blob.mime_type)})
    return {"sdk":google.genai.__version__,"pillow":Image.__version__,"cases":rows}

if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
