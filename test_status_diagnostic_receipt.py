import asyncio
import importlib.util
import json
import unittest
from status_diagnostic_receipt import review,diagnostic


def shapes():
    e={"message":"synthetic diagnostic","code":429,"type":"demo"}
    return [
        ("object",{"error":e}),
        ("direct",e),
        ("wrapped",[{"error":e}]),
        ("ambiguous",[{"error":e},{"error":{"message":"second"}}]),
        ("bare_list",[e]),
        ("empty_list",[]),
        ("nontext",{"error":{"message":123}}),
        ("empty_text",[{"error":{"message":""}}]),
        ("null",{"error":None}),
        ("mixed",[{"error":e},None]),
    ]


class StatusDiagnosticTests(unittest.TestCase):
    def test_shape_and_body_identity_are_separate(self):
        body=shapes()[2][1]
        source,message=diagnostic(body)
        self.assertEqual((source,message),("single_wrapped_error","synthetic diagnostic"))
        old=review(429,body,body,429,"Error code: 429")
        self.assertTrue(old["sdk_body_profile_matches"])
        self.assertFalse(old["display_matches"])
        candidate=review(429,body,body,429,"Error code: 429 - "+message)
        self.assertTrue(candidate["display_matches"])
        self.assertFalse(review(429,body,body[0]["error"],429,"Error code: 429 - "+message)["sdk_body_profile_matches"])
        self.assertNotIn(message,json.dumps(candidate))

    def test_declared_singular_message_and_ambiguity(self):
        for name,body in shapes():
            source,message=diagnostic(body)
            self.assertEqual(message is not None,name in ("object","direct","wrapped"),name)
        self.assertFalse(review(400,{"error":{"code":1}},{"code":True},400,"Error code: 400")["sdk_body_profile_matches"])


def native():
    import openai,httpx2
    if openai.__version__!="3.76.1":raise ValueError("pinned SDK required")
    records=[]
    def capture(status,name,body,e,mode):
        records.append(dict(mode=mode,status=status,shape=name,
                            exception_class=type(e).__name__,
                            **review(status,body,e.body,e.status_code,str(e))))
    def sync():
        for status in (400,429,503):
            for name,body in shapes():
                with httpx2.Client(transport=httpx2.MockTransport(lambda _:httpx2.Response(status,json=body))) as mock:
                    client=openai.OpenAI(api_key="offline-placeholder",base_url="http://example.invalid",http_client=mock,max_retries=0)
                    try:client.models.list()
                    except openai.APIStatusError as e:capture(status,name,body,e,"sync")
                    else:raise AssertionError("expected mock status error")
    async def async_run():
        for status in (400,429,503):
            for name,body in shapes():
                async with httpx2.AsyncClient(transport=httpx2.MockTransport(lambda _:httpx2.Response(status,json=body))) as mock:
                    client=openai.AsyncOpenAI(api_key="offline-placeholder",base_url="http://example.invalid",http_client=mock,max_retries=0)
                    try:await client.models.list()
                    except openai.APIStatusError as e:capture(status,name,body,e,"async")
                    else:raise AssertionError("expected mock status error")
    sync();asyncio.run(async_run())
    return {"sdk":openai.__version__,"cases":records}


@unittest.skipUnless(importlib.util.find_spec("openai") and importlib.util.find_spec("httpx2"),"native SDK optional")
class NativeStatusTests(unittest.TestCase):
    def test_actual_mock_surfaces(self):
        import openai
        if openai.__version__!="3.76.1":self.skipTest("pinned SDK required")
        result=native()
        rows=result["cases"]
        self.assertEqual(len(rows),60)
        self.assertTrue(all(r["sdk_body_profile_matches"] and r["status_matches"] for r in rows))
        self.assertEqual([r["shape"] for r in rows if not r["display_matches"]],["wrapped"]*6)
        self.assertTrue(all(r["status_only_display"] for r in rows if r["shape"]=="wrapped"))


if __name__=="__main__":print(json.dumps(native(),indent=2))
