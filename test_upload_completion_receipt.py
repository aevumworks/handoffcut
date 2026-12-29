import copy
import json
import unittest
from upload_completion_receipt import review,sha

def encode(o):return json.dumps(o,separators=(",",":")).encode()
payload=b"fixture-data"
def fixture():
    c={"upload_id":"upload_fixture","file_id":"file_fixture","bytes":len(payload),"sha256":sha(payload)}
    o={"capture_complete":True,"completion_request":{"method":"POST","path":"/v1/uploads/upload_fixture/complete"},
       "completion_status":200,"upload":{"id":"upload_fixture","object":"upload","status":"completed","bytes":len(payload),
       "file":{"id":"file_fixture","object":"file","bytes":len(payload)}},"receiver_request":{"method":"GET","path":"/v1/files/file_fixture/content"},
       "receiver_status":200,"sdk_outcome":"returned"}
    return c,o
def check(c,o,b=payload):
    raw=encode(c);return review(raw,encode(o),b,sha(raw))
class Completion(unittest.TestCase):
    def test_known(self):
        c,o=fixture();self.assertTrue(check(c,o)["matched"])
    def test_null_with_exact_receiver_even_if_sdk_rejects(self):
        c,o=fixture()
        o["upload"]["file"]["bytes"]=None;o["sdk_outcome"]="validation_error"
        r=check(c,o);self.assertTrue(r["matched"]);self.assertEqual(r["nested_size_declaration"],"unknown")
    def test_null_without_exact_receiver(self):
        c,o=fixture();o["upload"]["file"]["bytes"]=None
        for b in (None,b"changed-data",b""):
            with self.subTest(b=b):self.assertFalse(check(c,o,b)["matched"])
    def test_raw_null_missing_zero_string_bool_differ(self):
        c,o=fixture();f=o["upload"]["file"]
        for value,decl in ((0,"mismatch"),("12","invalid"),(True,"invalid"),(-1,"invalid"),(12.0,"invalid")):
            f["bytes"]=value;result=check(c,o);self.assertEqual(result["nested_size_declaration"],decl);self.assertFalse(result["matched"])
        del f["bytes"];self.assertEqual(check(c,o)["nested_size_declaration"],"missing");self.assertFalse(check(c,o)["matched"])
    def test_exact_receiver_cannot_fix_wrong_identity(self):
        c,o=fixture();o["upload"]["file"]["id"]="other";r=check(c,o)
        self.assertTrue(r["receiver_bytes_match"]);self.assertFalse(r["matched"])
    def test_other_completion_negative_controls(self):
        c,o=fixture()
        for key,value in (("id","other"),("bytes",None),("status","pending"),("object","file")):
            bad=copy.deepcopy(o);bad["upload"][key]=value;self.assertFalse(check(c,bad)["matched"])
        for key,value in (("capture_complete",False),("receiver_status",404),("completion_status",400),
                          ("receiver_request",{"method":"GET","path":"/v1/files/other/content"}),
                          ("completion_request",{"method":"POST","path":"/v1/uploads/other/complete"})):
            bad=copy.deepcopy(o);bad[key]=value;self.assertFalse(check(c,bad)["matched"])
    def test_same_size_wrong_content(self):
        c,o=fixture();self.assertFalse(check(c,o,b"changed-data")["matched"])
    def test_zero_byte_actual_file(self):
        c,o=fixture();c["bytes"]=0;c["sha256"]=sha(b"");o["upload"]["bytes"]=0;o["upload"]["file"]["bytes"]=0
        self.assertTrue(check(c,o,b"")["matched"])
    def test_pin_and_duplicates(self):
        c,o=fixture();raw=encode(c)
        with self.assertRaises(ValueError):review(raw,encode(o),payload,"0"*64)
        with self.assertRaises(ValueError):review(raw,b'{"capture_complete":true,"capture_complete":false}',payload,sha(raw))
if __name__=="__main__":unittest.main()
