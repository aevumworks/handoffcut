"""Native optional SDK gates; both HTTP and transport faults remain offline."""
import importlib.util
import unittest
from response_envelope_gate import request_once


@unittest.skipUnless(importlib.util.find_spec("openai") and importlib.util.find_spec("httpx2"),"optional SDK")
class Gate(unittest.TestCase):
    def test_gate_native_transport_and_stream_refusal(self):
        import httpx2
        from openai import OpenAI
        calls=[]
        def handler(request):
            calls.append(request.url.path)
            raise httpx2.ConnectError("fictional failure",request=request)
        with OpenAI(api_key="fixture",base_url="https://local.invalid/v1",
                    http_client=httpx2.Client(transport=httpx2.MockTransport(handler),trust_env=False)) as client:
            with self.assertRaises(ValueError):
                request_once(client,"responses",model="fixture",input="fixture",stream=True)
            self.assertFalse(calls)
            r,obj=request_once(client,"responses",model="fixture",input="fixture",stream=False)
            self.assertEqual(r["outcome"],"sdk_error")
            self.assertIsNone(obj)
            self.assertEqual(len(calls),1)

    def test_gate_fixture_roster(self):
        from response_envelope_gate_native import main
        import contextlib
        import io
        import json
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf):
            main()
        data=json.loads(buf.getvalue())
        self.assertEqual(len(data["cases"]),22)
        self.assertEqual(sum(r["parsed"] for r in data["cases"]),2)
        self.assertTrue(all(r["calls"]==1 for r in data["cases"]))
