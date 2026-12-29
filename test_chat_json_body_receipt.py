import hashlib,json,unittest
from chat_json_body_receipt import review,LIMIT

def payload():
    return {"object":"chat.completion","id":"example","model":"example","created":0,
        "choices":[{"index":0,"finish_reason":"stop","message":{"role":"assistant","content":"fixture"}}]}
def enc(o):return json.dumps(o).encode()

class ChatBodyTests(unittest.TestCase):
    def test_structure_and_digest(self):
        raw=enc(payload())
        result=review(raw,200,"application/json; charset=UTF-8",1)
        self.assertTrue(result["envelope_qualified"])
        self.assertEqual(result["body_sha256"],hashlib.sha256(raw).hexdigest())
        self.assertFalse(result["retry_authorized"]);self.assertFalse(result["business_completion_verified"])
        cases=[(b"",200,"application/json",1,"invalid_json"),
               (b'{"x":NaN}',200,"application/json",1,"invalid_json"),
               (b'{"x":1,"x":2}',200,"application/json",1,"invalid_json"),
               (b'[]',200,"application/json",1,"not_object"),
               (enc({"error":None}),200,"application/json",1,"error_member"),
               (enc({**payload(),"created":True}),200,"application/json",1,"identity"),
               (raw,201,"application/json",1,"http_status"),
               (raw,200,"text/plain",1,"content_type"),
               (raw,200,"application/json",2,"choice_count")]
        for body,status,mime,n,reason in cases:
            result=review(body,status,mime,n)
            self.assertEqual(result["reason"],reason)
            self.assertFalse(result["envelope_qualified"])
        for index in (True,-1,1):
            obj=payload();obj["choices"][0]["index"]=index
            self.assertFalse(review(enc(obj),200,"application/json",1)["envelope_qualified"])
    def test_unavailable_inputs(self):
        for n in (0,True,129,"1"):
            with self.assertRaises(ValueError):review(b"{}",200,"application/json",n)
        with self.assertRaises(ValueError):review(b"x"*(LIMIT+1),200,"application/json",1)
        with self.assertRaises(ValueError):review("{}",200,"application/json",1)
