import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from session_approval_boundary import review

def call(i):return {"type":"function_call","callId":i}
def result(i):return {"type":"function_call_result","callId":i}
def message():return {"type":"message","role":"user"}

class ApprovalBoundaryTests(unittest.TestCase):
    def test_pending_parallel_and_out_of_order_results(self):
        for items,state in (([], "settled"),([message(),call("a")],"pending"),
                ([call("a"),call("b"),result("b")],"pending"),
                ([call("a"),call("b"),result("b"),result("a"),message()],"settled"),
                ([call("a"),message(),result("a")],"invalid"),
                ([call("a"),result("b")],"invalid"),
                ([call("a"),call("a")],"invalid"),
                ([call("a"),call("b"),result("a"),call("c")],"invalid")):
            r=review(items)
            self.assertEqual(r["state"],state)
            self.assertFalse(r["dispatch_authorized"])
            self.assertFalse(r["approval_authorized"])
        with self.assertRaises(ValueError):review([{"type":"unknown"}])

    def test_cli_pin_and_states(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"snapshot.json"
            for items,code in (([call("a")],1),([call("a"),message()],1),([call("a"),result("a")],0)):
                p.write_text(json.dumps(items),encoding="utf8")
                pin=hashlib.sha256(p.read_bytes()).hexdigest()
                cmd=[sys.executable,"-S","-B","session_approval_boundary.py",str(p),"--require-snapshot-sha256"]
                r=subprocess.run(cmd+[pin],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertNotIn(b'"dispatch_authorized": true',r.stdout)
                self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
