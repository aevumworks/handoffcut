import hashlib,json,unittest
from first_action_receipt import review

def encode(x):return json.dumps(x,separators=(",",":")).encode()
ARGS='{"color":"blue","count":1}'
def fixture():
    ids=dict(operation_id="operation-A",request_id="request-1",call_id="call-A",tool_name="draft")
    a=encode(dict(schema="handoffcut.first-action.v1",user_messages=["red","blue"],arguments_sha256=hashlib.sha256(ARGS.encode()).hexdigest(),**ids))
    b=dict(user_messages=["red","blue"],arguments=ARGS,capture_complete=True,**ids)
    return a,b,hashlib.sha256(a).hexdigest()
class ActionTests(unittest.TestCase):
    def test_scope_and_independent_failures(self):
        a,b,pin=fixture()
        self.assertTrue(review(a,encode(b),pin)["matches"])
        cases={"user_messages":["red"],"arguments":'{"color":"blue","count":true}',
               "request_id":"request-2","call_id":"call-B","tool_name":"other","operation_id":"operation-B",
               "capture_complete":False}
        for k,v in cases.items():
            r=review(a,encode(dict(b,**{k:v})),pin)
            self.assertFalse(r["matches"])
            self.assertFalse(r["dispatch_authorized"])
            self.assertFalse(r["replay_authorized"])
        # Byte-exact approval deliberately distinguishes equivalent reformatting.
        self.assertFalse(review(a,encode(dict(b,arguments='{"count":1, "color":"blue"}')),pin)["matches"])
    def test_invalid_or_unpinned(self):
        a,b,p=fixture()
        for raw,pin in [(encode(b),"0"*64),(encode(dict(b,arguments='{"color":"red","color":"blue"}')),p),
                        (encode(dict(b,arguments='{"number":NaN}')),p),(encode(dict(b,arguments="[]")),p),
                        (encode(dict(b,capture_complete=1)),p),(b'{"capture_complete":true,"capture_complete":false}',p)]:
            with self.assertRaises(ValueError):review(a,raw,pin)
