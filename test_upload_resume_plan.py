import unittest
from upload_resume_plan import plan, review
import hashlib
import json

class ResumePlanTests(unittest.TestCase):
    def test_duplicates_reconcile(self):
        events=[{"input":x,"event":"start"} for x in ("a","b")]
        events += [{"input":x,"event":"accepted","file_id":"same"} for x in ("a","b")]
        self.assertEqual(plan(["a","b","c"],events,complete=True),
            {"reuse_candidates":{},"reconcile":["a","b"],"unadmitted_in_observed_operation":["c"]})
    def test_pending_and_incomplete(self):
        events=[{"input":"a","event":"start"}]
        self.assertEqual(plan(["a","b"],events,complete=True)["reconcile"],["a"])
        self.assertEqual(plan(["a","b"],events,complete=False)["reconcile"],["a","b"])
    def test_malformed(self):
        for events in ([{"input":"a","event":"accepted","file_id":"f"}],
                       [{"input":"a","event":"start"}]*2,
                       [{"input":"unplanned","event":"start"}],
                       [{"input":[],"event":"start"}]):
            with self.assertRaises(ValueError): plan(["a"],events,complete=True)
        with self.assertRaises(ValueError): plan(["a","a"],[],complete=True)
    def test_pin_and_operation(self):
        c=json.dumps({"operation_id":"batch-1","inputs":["a","b"]}).encode()
        o=json.dumps({"operation_id":"batch-1","complete":True,"events":[]}).encode()
        pin=hashlib.sha256(c).hexdigest()
        self.assertEqual(review(c,o,pin)["unadmitted_in_observed_operation"],["a","b"])
        with self.assertRaises(ValueError):review(c,o,"0"*64)
        with self.assertRaises(ValueError):review(c,o.replace(b"batch-1",b"batch-2"),pin)
    def test_cli(self):
        import tempfile, subprocess, sys
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            c=Path(d)/"contract.json";o=Path(d)/"observation.json"
            c.write_text(json.dumps({"operation_id":"batch-1","inputs":["a","b"]}))
            o.write_text(json.dumps({"operation_id":"batch-1","complete":True,"events":[{"input":"a","event":"start"}]}))
            pin=hashlib.sha256(c.read_bytes()).hexdigest()
            cmd=[sys.executable,"-S","upload_resume_plan.py",str(c),str(o),"--require-contract-sha256"]
            r=subprocess.run(cmd+[pin],capture_output=True)
            self.assertEqual(r.returncode,1)
            self.assertEqual(json.loads(r.stdout)["reconcile"],["a"])
            self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
            o.write_text(json.dumps({"operation_id":"batch-1","complete":True,"events":[]}))
            self.assertEqual(subprocess.run(cmd+[pin],capture_output=True).returncode,0)
