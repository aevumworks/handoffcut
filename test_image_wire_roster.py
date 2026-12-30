import asyncio
import base64
import json
import unittest
from image_part_pixels import png_bytes
from image_wire_roster import review_roster

try:
    from PIL import Image
    import httpx2,openai
    from google import genai
    from google.genai import types
except ImportError:
    Image=None


@unittest.skipUnless(Image is not None,"requires both offline SDKs and Pillow")
class WireImageTests(unittest.TestCase):
    def test_two_actual_sdks_on_mock_wire(self):
        approved=[Image.new("RGBA",(3,3),(251,12,8,120)),
                  Image.new("RGBA",(3,3),(20,48,220,255))]
        changed=approved[0].convert("RGB")
        cases={"exact":approved,"swapped":approved[::-1],"missing":approved[:1],
               "duplicate":[approved[0],approved[0]],"flattened":[changed,approved[1]]}
        for provider in ("openai","gemini"):
            for name,images in cases.items():
                with self.subTest(provider=provider,case=name):
                    captures=[]
                    def fake(req):
                        assert req.url.host=="fixture.invalid"
                        captures.append(json.loads(req.content))
                        # Complete locally with a fictional error: no model,
                        # account, endpoint or real receiver is contacted.
                        return httpx2.Response(400,json={"error":{"message":"fixture","code":400,"status":"INVALID_ARGUMENT"}})
                    if provider=="openai":
                        content=[{"type":"input_image","detail":"auto",
                            "image_url":"data:image/png;base64,"+base64.b64encode(png_bytes(im)).decode("ascii")}
                            for im in images]
                        with openai.OpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,
                                http_client=httpx2.Client(transport=httpx2.MockTransport(fake),trust_env=False)) as client:
                            with self.assertRaises(openai.BadRequestError):
                                client.responses.create(model="fixture",input=[{"role":"user","content":content}])
                    else:
                        client=genai.Client(api_key="fictional",http_options=types.HttpOptions(
                            base_url="https://fixture.invalid",httpx_client=httpx2.Client(
                            transport=httpx2.MockTransport(fake),trust_env=False),
                            httpx_async_client=httpx2.AsyncClient(transport=httpx2.MockTransport(fake),trust_env=False)))
                        try:
                            with self.assertRaises(genai.errors.ClientError):
                                client.models.generate_content(model="fixture",contents=types.Content(role="user",
                                    parts=[types.Part.from_bytes(data=png_bytes(im),mime_type="image/png") for im in images]))
                        finally:
                            client.close()
                            asyncio.run(client.aio.aclose())
                    self.assertEqual(len(captures),1)
                    result=review_roster(approved,captures[0],provider)
                    self.assertEqual(result["status"],"compared")
                    self.assertEqual(result["matched"],name=="exact")
                    if name=="missing":
                        self.assertEqual(result["observed_count"],1)
                    if name=="flattened":
                        self.assertIn("alpha_samples",result["different_images"][0]["fields"])

    def test_malformed_and_remote_captures_refuse(self):
        approved=[Image.new("RGBA",(1,1),(100,20,0,140))]
        for url in ("https://example.invalid/image.png","data:image/png;base64,!",
                    "data:image/gif;base64,AA=="):
            body={"input":[{"role":"user","content":[{"type":"input_image","image_url":url}]}]}
            self.assertFalse(review_roster(approved,body,"openai")["matched"])
        body={"contents":[{"role":"user","parts":[{"text":"not an image"}]}]}
        self.assertFalse(review_roster(approved,body,"gemini")["matched"])
        # A valid encoded image mislabeled as JPEG is a different receipt,
        # rather than an unavailable decode.
        raw=base64.b64encode(png_bytes(approved[0])).decode()
        body={"input":[{"role":"user","content":[{"type":"input_image",
               "image_url":"data:image/jpeg;base64,"+raw}]}]}
        r=review_roster(approved,body,"openai")
        self.assertEqual(r["different_images"],[{"ordinal":0,"fields":["mime_type"]}])
