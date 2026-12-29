import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from endpoint_completion_receipt import review,sha

def enc(x):return json.dumps(x,sort_keys=True).encode()

class EndpointCompletionTests(unittest.TestCase):
    def setUp(self):
        self.plan={"url":"https://eu.api.openai.com/v1/chat/completions","max_completion_tokens":256,
                   "store_policy":"explicit_false","cache_key_policy":"either"}
        self.raw=enc(self.plan);self.pin=sha(self.raw)
        self.obs={"url":self.plan["url"],"request_fields":{"max_completion_tokens":256,"store":False,"stream":True,
                  "stream_options":{"include_usage":True}},"cache_key_present":False,
                  "terminal":{"finish_reasons":[{"index":0,"reason":"stop"}],"done":True,"usage_seen":True},"sdk_final":True}
    def test_wire_policy_independent_of_host_classification(self):
        self.assertTrue(review(self.raw,enc(self.obs),self.pin)["completion_ready"])
        for mutation,label in (
            (lambda x:x.update(url="https://api.openai.com/v1/chat/completions"),"endpoint"),
            (lambda x:x["request_fields"].update(max_tokens=256),"token_field"),
            (lambda x:x["request_fields"].update(max_completion_tokens=True),"token_field"),
            (lambda x:x["request_fields"].update(store=True),"store_policy"),
            (lambda x:x["request_fields"].pop("store"),"store_policy"),
            (lambda x:x["request_fields"].update(store=0),"store_policy"),
            (lambda x:x["request_fields"].update(stream_options={"include_usage":1}),"stream_usage_request"),
            (lambda x:x["request_fields"].update(stream=False),"stream_usage_request")):
            x=copy.deepcopy(self.obs);mutation(x)
            r=review(self.raw,enc(x),self.pin);self.assertFalse(r["completion_ready"])
            self.assertEqual(r["request_differences"],[label])
            self.assertFalse(r["dispatch_authorized"]);self.assertFalse(r["retry_authorized"])
        other=dict(self.plan,cache_key_policy="present")
        self.assertEqual(review(enc(other),enc(self.obs),sha(enc(other)))["request_differences"],["cache_key_policy"])
        x=copy.deepcopy(self.obs);x["request_fields"].pop("store")
        other=dict(self.plan,store_policy="absent")
        self.assertTrue(review(enc(other),enc(x),sha(enc(other)))["completion_ready"])

    def test_wire_admission_does_not_imply_terminal(self):
        for terminal in (
            {"finish_reasons":[],"done":False,"usage_seen":False},
            {"finish_reasons":[{"index":1,"reason":"stop"}],"done":True,"usage_seen":True},
            {"finish_reasons":[{"index":0,"reason":"length"}],"done":True,"usage_seen":True},
            {"finish_reasons":[{"index":0,"reason":"stop"}]*2,"done":True,"usage_seen":True},
            {"finish_reasons":[{"index":0,"reason":"stop"}],"done":False,"usage_seen":True},
            {"finish_reasons":[{"index":0,"reason":"stop"}],"done":True,"usage_seen":False}):
            x=dict(self.obs,terminal=terminal)
            r=review(self.raw,enc(x),self.pin)
            self.assertTrue(r["request_matched"]);self.assertFalse(r["completion_ready"])
            self.assertTrue(r["sdk_final_without_required_terminal"])
            self.assertFalse(review(self.raw,enc(dict(x,sdk_final=False)),self.pin)["sdk_final_without_required_terminal"])
        self.assertFalse(review(self.raw,enc(dict(self.obs,sdk_final=False)),self.pin)["completion_ready"])

    def test_cli_and_invalid_evidence(self):
        for url in ("https://eu.api.openai.com.example.invalid/v1/chat/completions?x=1",
                    "https://user@eu.api.openai.com/v1/chat/completions","https://eu.api.openai.com:443/v1/chat/completions",
                    "http://eu.api.openai.com/v1/chat/completions"):
            with self.subTest(url=url):
                x=dict(self.obs,url=url)
                with self.assertRaises(ValueError):review(self.raw,enc(x),self.pin)
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"a",Path(d)/"b";a.write_bytes(self.raw);b.write_bytes(enc(self.obs))
            cmd=[sys.executable,"-S","-B","endpoint_completion_receipt.py",str(a),str(b),"--require-approved-sha256",self.pin]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            b.write_bytes(enc(dict(self.obs,sdk_final=False)))
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            b.write_bytes(b'{"sdk_final":true,"sdk_final":false}')
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
