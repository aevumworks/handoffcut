"""Actual Gemini SDK serialization into an in-process fictional receiver only."""
import asyncio
import json
from io import BytesIO
import httpx2
from google import genai
from google.genai import types
from PIL import Image
from image_display_orientation_native import fixture
from image_display_orientation import normalized_png
from image_part_pixels import png_bytes
from mixed_image_wire_receipt import review_mixed

def run():
    with Image.open(BytesIO(fixture("PNG",6))) as a,Image.open(BytesIO(fixture("PNG",2))) as b:
        approved=[("text","图 A"),("image",a),("text","图 B"),("image",b),("text","比较")]
        text=lambda x:types.Part(text=x)
        img=lambda x:types.Part.from_bytes(data=normalized_png(x),mime_type="image/png")
        good=[text("图 A"),img(a),text("图 B"),img(b),text("比较")]
        cases={"exact":good,"wrong_label":[text("图 B"),good[1],text("图 A"),good[3],good[4]],
               "missing_label":[good[0],good[1],good[3],good[4]],
               "swap_images":[good[0],good[3],good[2],good[1],good[4]],
               "raw_first":[good[0],types.Part.from_bytes(data=png_bytes(a),mime_type="image/png"),*good[2:]],
               "moved_prompt":[good[4],*good[:4]]}
        out=[]
        for name,parts in cases.items():
            captures=[]
            def fake(req):
                if req.url.host!="fixture.invalid":raise ValueError("unexpected fixture host")
                captures.append(json.loads(req.content))
                return httpx2.Response(400,json={"error":{"message":"fixture","code":400,"status":"INVALID_ARGUMENT"}})
            c=genai.Client(api_key="fictional",http_options=types.HttpOptions(base_url="https://fixture.invalid",
                httpx_client=httpx2.Client(transport=httpx2.MockTransport(fake),trust_env=False),
                httpx_async_client=httpx2.AsyncClient(transport=httpx2.MockTransport(fake),trust_env=False)))
            try:
                try:c.models.generate_content(model="fixture",contents=types.Content(role="user",parts=parts))
                except genai.errors.ClientError:pass
            finally:
                c.close();asyncio.run(c.aio.aclose())
            if len(captures)!=1:raise ValueError("one request fixture")
            receipt=review_mixed(approved,captures[0])
            if receipt["matched"]!=(name=="exact"):raise ValueError("unexpected receipt "+name+str(receipt))
            out.append({"case":name,**receipt})
        return {"sdk":genai.__version__,"cases":out}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
