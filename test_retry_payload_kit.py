import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parent
class RetryKit(unittest.TestCase):
    def test_fixed_captured_traces(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            with ZipFile(ROOT/"retry-payload-kit.zip") as z:
                for n in ("retry_payload_receipt.py","retry_payload_kit_demo.py"):
                    self.assertEqual(z.read(n),(ROOT/n).read_bytes())
                z.extractall(d)
            p=subprocess.run([sys.executable,"-I","-S",str(d/"retry_payload_kit_demo.py")],capture_output=True)
            self.assertEqual(p.returncode,0,p.stderr)
            rows=json.loads(p.stdout)
            self.assertEqual(len(rows),24)
            self.assertEqual(sum(r["accepted"] for r in rows),16)
            self.assertTrue(all(not r["remote_effect_known"] for r in rows))
