import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parent
FIXTURE=ROOT/"examples"/"openai-format-parser"/"final-captures.json"
PIN="e8b582725ebc32e7ac6af3b6fc0cb34fdd36ff0485dfe3c28533c821f491050e"
FORMAT={"type":"json_schema","strict":True,"name":"Answer",
        "schema":{"properties":{"answer":{"title":"Answer","type":"string"}},
                  "required":["answer"],"title":"Answer","type":"object","additionalProperties":False}}

def encode(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()

class ReviewTest(unittest.TestCase):
    def test_native_capture_cli(self):
        raw=FIXTURE.read_bytes()
        self.assertEqual(sha(raw),PIN)
        capture=json.loads(raw)
        plan={"schema":"final-phase-plan-v1","response_id":"resp_fixture",
              "message_id":"final","approved_format":FORMAT}
        approved=encode(plan)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            a=root/"plan.json";a.write_bytes(approved)
            b=root/"capture.json"
            def run(value,expected,reason,plan_pin=None,capture_pin=None):
                raw=value if isinstance(value,bytes) else encode(value)
                b.write_bytes(raw)
                p=subprocess.run([sys.executable,"-S","-B",str(ROOT/"final_phase_review.py"),str(a),str(b),
                    "--require-plan-sha256",plan_pin or sha(approved),
                    "--require-capture-sha256",capture_pin or sha(raw)],capture_output=True,text=True)
                self.assertEqual(p.returncode,expected,(p.stdout,p.stderr))
                report=json.loads(p.stdout)
                self.assertEqual(report["reason"],reason)
                self.assertNotIn("parsed",report)
                self.assertNotIn("approved",p.stdout.replace("unapproved",""))
                self.assertNotIn("draft",p.stdout)
            good={"single","comment-first","comment-last","two-commentary"}
            for label,value in capture.items():
                with self.subTest(label=label):
                    run(value,0 if label in good else 1,"match" if label in good else "final_contract_mismatch")
            valid=capture["single"]
            wrong=copy.deepcopy(valid);wrong["response_id"]="other"
            run(wrong,1,"wrong_response_identity")
            wrong=copy.deepcopy(valid);wrong["messages"][0]["id"]="other"
            run(wrong,1,"wrong_final_owner")
            wrong=copy.deepcopy(valid);wrong["messages"][0]["content"][0]["parsed"]={"answer":"alternate"}
            run(wrong,1,"final_contract_mismatch")
            wrong=copy.deepcopy(valid);wrong["wire_format"]={"type":"text"}
            run(wrong,1,"final_contract_mismatch")
            run(valid,2,"invalid_or_unapproved_capture",plan_pin="0"*64)
            run(valid,2,"invalid_or_unapproved_capture",capture_pin="0"*64)
            run(b'{"schema":"x","schema":"y"}',2,"invalid_or_unapproved_capture")
            run(b'{"schema":NaN}',2,"invalid_or_unapproved_capture")

    def test_documented_examples(self):
        folder=FIXTURE.parent
        p=folder/"final-approved.json"
        plan_pin="59bc71b580e062f5fdda41b6d532ef02145469af131470d276cf6c2b4076ecee"
        self.assertEqual(sha(p.read_bytes()),plan_pin)
        native=json.loads(FIXTURE.read_bytes())
        for label,name,hash_value,rc in (
            ("comment-first","final-good.json","baeb83b38a9950eef611f1fd2a621905b678bc0d113170022db0d8461fd0d38f",0),
            ("two-finals","final-ambiguous.json","a0bd26001d0a1547f1b7a579ba36643f442b1d2dcfc0625beb7d1097d53a0dc7",1)):
            c=folder/name
            self.assertEqual(sha(c.read_bytes()),hash_value)
            self.assertEqual(json.loads(c.read_bytes()),native[label])
            r=subprocess.run([sys.executable,"-S","-B",str(ROOT/"final_phase_review.py"),str(p),str(c),
                "--require-plan-sha256",plan_pin,"--require-capture-sha256",hash_value],capture_output=True,text=True)
            self.assertEqual(r.returncode,rc,(r.stdout,r.stderr))
