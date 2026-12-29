import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from upload_part_plan_receipt import review

def sha(b): return hashlib.sha256(b).hexdigest()
def raw(value): return json.dumps(value, sort_keys=True).encode()

class UploadPartPlanTests(unittest.TestCase):
    def setUp(self):
        self.c={"source_size":5,"part_size":2,"parts":[
            {"bytes":len(b),"sha256":sha(b)} for b in (b"ab",b"cd",b"e")]}
        self.o={"trace_complete":True,"upload_id":"upload","create_bytes":5,
                "parts":[{"id":str(i),"upload_id":"upload",**part}
                         for i,part in enumerate(self.c["parts"])],
                "complete":{"upload_id":"upload","part_ids":["0","1","2"]}}
    def check(self,c=None,o=None,pin=None):
        a=raw(self.c if c is None else c)
        return review(a,raw(self.o if o is None else o),sha(a) if pin is None else pin)
    def test_exact_roster_with_response_order_not_completion_order(self):
        self.assertTrue(self.check()["matched"])
        other=copy.deepcopy(self.o)
        other["parts"].reverse()
        self.assertTrue(self.check(o=other)["matched"])
        for ids in (["1","0","2"],["0","0","2"],["0","1"],["0","1","3"]):
            other=copy.deepcopy(self.o);other["complete"]["part_ids"]=ids
            self.assertFalse(self.check(o=other)["matched"])
        other=copy.deepcopy(self.o);other["parts"][0]["sha256"]=sha(b"AB")
        self.assertIn("ordered_part_content_changed",self.check(o=other)["violations"])
        other=copy.deepcopy(self.o);other["parts"][0]["upload_id"]="other"
        self.assertIn("wrong_part_upload_id",self.check(o=other)["violations"])
        other=copy.deepcopy(self.o);other["complete"]["upload_id"]="other"
        self.assertIn("wrong_completion_upload_id",self.check(o=other)["violations"])
        other=copy.deepcopy(self.o);other["parts"].append(other["parts"][0])
        self.assertIn("duplicate_observed_part_id",self.check(o=other)["violations"])
        other=copy.deepcopy(self.o);other["create_bytes"]=4
        self.assertIn("declared_size_changed",self.check(o=other)["violations"])
        other=copy.deepcopy(self.o);other["trace_complete"]=False
        self.assertIn("capture_incomplete",self.check(o=other)["violations"])
    def test_invalid_approved_plan_and_cli(self):
        for part_size in (0,-1,True,2**27):
            c=copy.deepcopy(self.c);c["part_size"]=part_size
            with self.assertRaises(ValueError):self.check(c=c)
        for n in (4,6):
            c=copy.deepcopy(self.c);c["source_size"]=n
            with self.assertRaises(ValueError):self.check(c=c)
        with self.assertRaises(ValueError):self.check(pin="0"*64)
        with self.assertRaises(ValueError):review(raw(self.c),b'{"trace_complete":true,"trace_complete":false}',sha(raw(self.c)))
        o=copy.deepcopy(self.o);o["parts"][0]["bytes"]=True
        with self.assertRaises(ValueError):self.check(o=o)
        empty={"source_size":0,"part_size":2,"parts":[]}
        o={"trace_complete":True,"upload_id":"upload","create_bytes":0,"parts":[],
           "complete":{"upload_id":"upload","part_ids":[]}}
        self.assertTrue(self.check(c=empty,o=o)["matched"])
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"approved.json";b=Path(d)/"observed.json"
            a.write_bytes(raw(self.c));b.write_bytes(raw(self.o))
            cmd=[sys.executable,"-S","-B","upload_part_plan_receipt.py",str(a),str(b),
                 "--require-contract-sha256",sha(a.read_bytes())]
            for code,other in [(0,self.o),(1,{**self.o,"trace_complete":False})]:
                b.write_bytes(raw(other));before=b.read_bytes()
                p=subprocess.run(cmd,capture_output=True,text=True,timeout=10)
                self.assertEqual(p.returncode,code,p.stderr)
                self.assertEqual(json.loads(p.stdout),self.check(o=other))
                self.assertEqual(b.read_bytes(),before)
            p=subprocess.run(cmd[:-1]+["0"*64],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,2)

if __name__=="__main__": unittest.main()
