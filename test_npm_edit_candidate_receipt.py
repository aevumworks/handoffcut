import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from npm_edit_candidate_receipt import review

class CandidateTests(unittest.TestCase):
    def test_failed_candidate_and_unapproved_change(self):
        original=b'{"name":"fictional","license":"ISC","private":true}'
        plan={"kind":"package","key":"license","value":"MIT"}
        pin=hashlib.sha256(original).hexdigest()
        good=b'{"name":"fictional","license":"MIT","private":true}'
        self.assertTrue(review(original,original,good,plan,0,pin)["candidate_ready"])
        for current,candidate,status in ((original,good,229),(good,good,0),
                (original,b'{"name":"fictional"',0),
                (original,b'{"name":"fictional","license":"MIT","private":1}',0),
                (original,b'{"name":"fictional","license":"MIT","private":true,"x":1}',0)):
            r=review(original,current,candidate,plan,status,pin)
            self.assertFalse(r["candidate_ready"])
            self.assertFalse(r["publication_authorized"])
            self.assertFalse(r["retry_authorized"])

    def test_exact_numbers_in_unrelated_fields(self):
        plan={"kind":"package","key":"license","value":"MIT"}
        for number, replacement, ready in (
            ("9007199254740993","9007199254740992",False),
            ("1.00000000000000001","1.0",False),
            ("0.10000000000000001","0.1",False),
            ("1e-400","0",False),
            ("1e400","2e400",False),
            ("1.00","1",True),
            ("0.125","1.25e-1",True),
            ("1","true",False),
            ("1",'"1"',False),
            ("1","1e100001",False),
        ):
            with self.subTest(number=number,replacement=replacement):
                original=('{"x":{"nested":['+number+']}}').encode()
                candidate=('{"x":{"nested":['+replacement+']},"license":"MIT"}').encode()
                result=review(original,original,candidate,plan,0,hashlib.sha256(original).hexdigest())
                self.assertEqual(result["candidate_ready"],ready)

    def test_scoped_registry_and_cli(self):
        original=b"@demo:registry=https://example.invalid/\n"
        plan={"kind":"scope-registry","key":"fetch-retries","value":"5"}
        good=original+b"fetch-retries=5\n"
        pin=hashlib.sha256(original).hexdigest()
        self.assertTrue(review(original,original,good,plan,0,pin)["candidate_ready"])
        self.assertFalse(review(original,original,b"fetch-retries=5\n",plan,0,pin)["candidate_ready"])
        self.assertFalse(review(original,original,good+b"other=value\n",plan,0,pin)["candidate_parseable"])
        with tempfile.TemporaryDirectory() as d:
            paths=[Path(d)/str(i) for i in range(4)]
            for p,data in zip(paths,[original,original,good,json.dumps(plan).encode()]):p.write_bytes(data)
            plan_pin=hashlib.sha256(paths[-1].read_bytes()).hexdigest()
            cmd=[sys.executable,"-S","-B","npm_edit_candidate_receipt.py",*map(str,paths),"--producer-exit","0",
                 "--require-approved-sha256",pin,"--require-plan-sha256"]
            self.assertEqual(subprocess.run(cmd+[plan_pin],capture_output=True).returncode,0)
            self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
            paths[2].write_bytes(b"")
            self.assertEqual(subprocess.run(cmd+[plan_pin],capture_output=True).returncode,1)
