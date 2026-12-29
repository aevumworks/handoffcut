import hashlib,json,unittest
from poll_hint_policy_receipt import review
def raw(x):return json.dumps(x,sort_keys=True).encode()
def compare(p,t):
    b=raw(p);return review(b,raw(t),hashlib.sha256(b).hexdigest())

class PollHintPolicyTests(unittest.TestCase):
    def setUp(self):
        self.each={"mode":"each-hint","interval_ms":None,"fallback_ms":1000}
        self.trace={"complete":True,"terminal":"completed","hints_ms":[10,40,90],
                    "waits_ms":[10,40,90],"custom_headers":[None]*4}

    def test_independent_modes_and_fallback(self):
        self.assertTrue(compare(self.each,self.trace)["matched"])
        first=dict(self.each,mode="first-hint")
        stale=dict(self.trace,waits_ms=[10]*3)
        self.assertEqual(compare(self.each,stale)["mismatched_wait_indexes"],[1,2])
        self.assertTrue(compare(first,stale)["matched"])
        fallback=dict(self.trace,hints_ms=[None,40,None],waits_ms=[1000,40,1000])
        self.assertTrue(compare(self.each,fallback)["matched"])
        self.assertTrue(compare(first,dict(fallback,waits_ms=[1000]*3))["matched"])
        fixed={"mode":"fixed","interval_ms":25,"fallback_ms":None}
        self.assertTrue(compare(fixed,dict(self.trace,waits_ms=[25]*3,custom_headers=["25"]*4))["matched"])
        self.assertFalse(compare(fixed,dict(self.trace,waits_ms=[25]*3))["matched"])

    def test_coverage_and_invalid_policy_refused(self):
        for t in (dict(self.trace,complete=False),dict(self.trace,terminal="unknown"),
                  dict(self.trace,waits_ms=[10]),dict(self.trace,custom_headers=[None]*3)):
            self.assertFalse(compare(self.each,t)["matched"])
        for t in (dict(self.trace,waits_ms=[0,40,90]),dict(self.trace,hints_ms=[True,40,90])):
            with self.assertRaises(ValueError):compare(self.each,t)
        for p in (dict(self.each,fallback_ms=0),dict(self.each,interval_ms=10),dict(self.each,mode="other")):
            with self.assertRaises(ValueError):compare(p,self.trace)
        with self.assertRaises(ValueError):review(raw(self.each),raw(self.trace),"0"*64)
        self.assertFalse(compare(self.each,self.trace)["polling_authorized"])
