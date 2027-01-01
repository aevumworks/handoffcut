import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from failed_turn_receipt import review
from failed_turn_native import replay,row

class FailedTurnTest(unittest.TestCase):
    def test_real_sqlite_reopen(self):
        actual=json.loads(json.dumps(replay()))
        self.assertEqual(actual,json.loads(Path("failed-turn-observed.json").read_text()))
        self.assertEqual((actual["cases"],actual["requests"]),(12,36))
        for r in actual["results"]:
            final=r["runs"][-1]
            bad=r["mode"]=="append_before_result" and r["initial_kind"]!="text"
            self.assertEqual(final["accepted"],not bad)
            self.assertEqual(final["receipt"]["matched"],not bad)
            self.assertEqual(len(final["audit"]),len(r["runs"]))
            if bad:self.assertTrue(final["receipt"]["failed_published"])
    def test_changed_prior_and_lost_settled_not_confused_with_failed(self):
        a=[row(0,"text")];s=[row(2,"text")];failed=["1"]
        self.assertTrue(review(a,s,failed,a+s)["matched"])
        b=[{**a[0],"text":"other text"}]+s
        self.assertEqual(review(a,s,failed,b)["changed"],["0"])
        self.assertEqual(review(a,s,failed,a)["missing"],["2"])
        self.assertFalse(review(a,s,failed,s+a)["order_match"])
        self.assertEqual(review(a,s,failed,a+[row(1,"image")]+s)["failed_published"],["1"])
        with self.assertRaises(ValueError):review(a,s,["0"],a+s)
    def test_cli_status_and_immutable_evidence(self):
        a=[row(0,"text")];s=[row(2,"text")]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"approved.json";q=Path(d)/"delivered.json"
            p.write_text(json.dumps({"before":a,"settled":s,"failed_ids":["1"]}))
            before=p.read_bytes();pin=hashlib.sha256(before).hexdigest()
            args=[sys.executable,"-S","-B","failed_turn_receipt.py",str(p),str(q),"--require-approved-sha256",pin]
            for rows,status in ((a+s,0),(a+[row(1,"image")]+s,1)):
                q.write_text(json.dumps(rows));raw=q.read_bytes()
                r=subprocess.run(args,capture_output=True,text=True,timeout=10)
                self.assertEqual(r.returncode,status,r.stderr)
                self.assertEqual(q.read_bytes(),raw)
                self.assertNotIn("invented",r.stdout)
            args[-1]="0"*64
            self.assertEqual(subprocess.run(args,capture_output=True,timeout=10).returncode,2)
            self.assertEqual(p.read_bytes(),before)
