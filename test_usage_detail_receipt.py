import hashlib,json,unittest
from usage_detail_receipt import review

def enc(o):return json.dumps(o,separators=(",",":"),sort_keys=True).encode()

class UsageDetailTests(unittest.TestCase):
    def setUp(self):
        self.plan=enc({"id":"fixture","model":"fixture"})
        self.pin=hashlib.sha256(self.plan).hexdigest()
        self.body={"id":"fixture","model":"fixture","object":"chat.completion",
                   "usage":{"prompt_tokens":10,"completion_tokens":4,"total_tokens":14,
                            "prompt_tokens_details":{"cached_tokens":0},"completion_tokens_details":{"reasoning_tokens":2}}}

    def check(self):return review(self.plan,enc(self.body),self.pin)
    def test_explicit_zero_vs_missing(self):
        r=self.check();self.assertEqual(r["exit"],0);self.assertEqual(r["observed_counts"]["cached_tokens"],0)
        self.assertFalse(r["billing_verified"]);self.assertFalse(r["account_quota_verified"])
        self.body["usage"]["prompt_tokens_details"].clear()
        r=self.check();self.assertEqual(r["exit"],2);self.assertNotIn("cached_tokens",r["observed_counts"])
        self.body["usage"]["prompt_tokens_details"]=None
        self.assertIn("prompt_tokens_details_null",self.check()["unavailable"])

    def test_numeric_subset_and_total(self):
        for value in (True,"0",-1,11):
            self.body["usage"]["prompt_tokens_details"]["cached_tokens"]=value
            self.assertEqual(self.check()["exit"],1)
        self.body["usage"]["prompt_tokens_details"]["cached_tokens"]=0
        self.body["usage"]["completion_tokens_details"]["reasoning_tokens"]=5
        self.assertIn("reasoning_tokens_exceeds_parent",self.check()["changed"])
        self.body["usage"]["total_tokens"]=13
        self.assertIn("total_mismatch",self.check()["changed"])

    def test_identity_and_unavailable(self):
        self.body.pop("usage");self.assertEqual(self.check()["exit"],2)
        self.body["id"]="other";self.assertEqual(self.check()["exit"],1)
        with self.assertRaises(ValueError):review(self.plan,enc(self.body),"0"*64)
        with self.assertRaises(ValueError):review(self.plan,b'{"object":"chat.completion","id":"x","id":"y"}',self.pin)
