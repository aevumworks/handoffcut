import hashlib,json,unittest
from cleanup_preview_receipt import review
def raw(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def check(p,t):
    b=raw(p);return review(b,raw(t),hashlib.sha256(b).hexdigest())
class CleanupPreviewTests(unittest.TestCase):
    def setUp(self):
        self.p={"scope_id":"fixture.17","disabled":False,"approved_actions":[["file","old"],["directory","session-old"]]}
        self.t={"scope_id":"fixture.17","complete":True,"disabled":False,"actions":[["directory","session-old"],["file","old"]],"failed":0,"reported_count":2}
    def test_identity_roster_and_summary(self):
        self.assertTrue(check(self.p,self.t)["matches"])
        self.assertFalse(check(self.p,self.t)["deletion_authorized"])
        for t in (dict(self.t,scope_id="fixture.18"),dict(self.t,complete=False),
                  dict(self.t,disabled=True),dict(self.t,reported_count=1),dict(self.t,failed=1),
                  dict(self.t,actions=[["directory","session-old"],["file","unrelated"]])):
            self.assertFalse(check(self.p,t)["matches"])
        with self.assertRaises(ValueError):check(self.p,dict(self.t,actions=[["file","old"]]*2))
    def test_disabled_and_bad_pin(self):
        p=dict(self.p,disabled=True,approved_actions=[])
        t=dict(self.t,disabled=True,actions=[],reported_count=0)
        self.assertTrue(check(p,t)["matches"])
        self.assertFalse(check(p,dict(t,actions=[["file","old"]],reported_count=1))["matches"])
        with self.assertRaises(ValueError):check(dict(self.p,disabled=True),self.t)
        with self.assertRaises(ValueError):review(raw(p),raw(t),"0"*64)
        with self.assertRaises(ValueError):check(p,dict(t,reported_count=False))
