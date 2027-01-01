import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from pi_modality_receipt import review
class PiTest(unittest.TestCase):
    def test_native_capture(self):
        d=json.loads(Path("pi-modality-observed.json").read_text())
        self.assertEqual(d["cases"],36);self.assertEqual(d["mismatches"],9)
        self.assertTrue(all(r["provider"]=="byok" and r["expected_input"]==["text"] and r["unexpected_input"]==["image"] for r in d["rows"] if not r["matched"]))
        self.assertEqual(sum(r["provider"]=="managed-control" and r["matched"] for r in d["rows"]),18)
    def test_missing_and_ambiguous(self):
        a=[{"provider":"p","id":"m","expected_input":["text"]}]
        self.assertEqual(review(a,{"providers":{}})["models"][0]["reason"],"missing_provider")
        self.assertEqual(review(a,{"providers":{"p":{"models":[]}}})["models"][0]["reason"],"missing_model")
        with self.assertRaises(ValueError):review(a,{"providers":{"p":{"models":[{"id":"m","input":["text"]},{"id":"m","input":["text"]}]}}})
    def test_cli_private_config_not_echoed_and_pin(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"plan.json";q=Path(d)/"models.json"
            p.write_text(json.dumps([{"provider":"p","id":"m","expected_input":["text"]}]))
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            args=[sys.executable,"-S","-B","pi_modality_receipt.py",str(p),str(q),"--require-approved-sha256",pin]
            for inp,status in ((["text"],0),(["text","image"],1)):
                q.write_text(json.dumps({"providers":{"p":{"apiKey":"invented-not-a-real-key","baseUrl":"http://unused.invalid","models":[{"id":"m","input":inp}]}}}))
                before=q.read_bytes();r=subprocess.run(args,capture_output=True,text=True,timeout=10)
                self.assertEqual(r.returncode,status,r.stderr)
                self.assertNotIn("invented-not-a-real-key",r.stdout)
                self.assertNotIn("unused.invalid",r.stdout)
                self.assertEqual(q.read_bytes(),before)
            args[-1]="0"*64
            self.assertEqual(subprocess.run(args,capture_output=True,timeout=10).returncode,2)
