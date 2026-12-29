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
