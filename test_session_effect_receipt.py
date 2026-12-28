import hashlib
import json
import unittest
from session_effect_receipt import review

def blob(obj):return json.dumps(obj,separators=(",",":")).encode()
def sha(data):return hashlib.sha256(data.encode()).hexdigest()
def entry(cid,marker):
    return {"call_id":cid,"tool_name":"record","arguments_sha256":sha('{"id":"'+marker+'"}'),"result_sha256":sha("ack:"+marker)}
def pair(cid,marker):
    return [{"type":"function_call","callId":cid,"name":"record","status":"completed","arguments":'{"id":"'+marker+'"}'},
            {"type":"function_call_result","callId":cid,"name":"record","status":"completed","output":{"type":"text","text":"ack:"+marker}}]

class ReceiptTest(unittest.TestCase):
    def verdict(self,items,**changes):
        ledger=blob({"schema":"handoffcut.session-effect.v1","session_id":"s","checkpoint_id":"c","effects":[entry("a","x"),entry("b","y")]})
        capture={"session_id":"s","checkpoint_id":"c","capture_complete":True,"items":items,**changes}
        return review(ledger,blob(capture),hashlib.sha256(ledger).hexdigest())
    def test_exact_and_parallel(self):
        a,b=pair("a","x"),pair("b","y")
        for items in (a+b,[a[0],b[0],b[1],a[1]],b+a):
            self.assertTrue(self.verdict(items)["matches"])
    def test_missing_duplicate_unexpected(self):
        a,b=pair("a","x"),pair("b","y")
        for items in ([],a,a+[b[0]],a+b+[a[1]],a+b+pair("c","z"),[a[1],a[0]]+b):
            self.assertFalse(self.verdict(items)["matches"])
    def test_exact_payload_status_and_binding(self):
        for field,value in (("arguments",'{"id": "x"}'),("status","in_progress"),("name","other")):
            a,b=pair("a","x"),pair("b","y");a[0][field]=value
            self.assertFalse(self.verdict(a+b)["matches"])
        a,b=pair("a","x"),pair("b","y");a[1]["output"]["text"]="ack:x "
        self.assertFalse(self.verdict(a+b)["matches"])
        for change in ({"session_id":"different"},{"checkpoint_id":"different"},{"capture_complete":False}):
            self.assertFalse(self.verdict(pair("a","x")+pair("b","y"),**change)["matches"])
    def test_unsupported(self):
        for items in ([{"type":"hosted_tool_call"}],[{"type":"function_call","callId":"x","name":"record","status":"completed","arguments":'{"a":1,"a":2}'}]):
            with self.assertRaises(ValueError):self.verdict(items)
        with self.assertRaises(ValueError):review(b"{}",b"{}","0"*64)

if __name__=="__main__":unittest.main()
