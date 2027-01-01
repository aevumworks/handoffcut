import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ts_emit_parity_receipt import review,snapshot

HERE=Path(__file__).resolve().parent
DEMO=HERE/"examples/ts-emit-parity"
PIN="4afbaa54f7de084f83bf47305d06fe1bf31bc931378df87e3334d5f66996b9cd"

class EmitParityTests(unittest.TestCase):
    def test_native(self):
        raw=(DEMO/"approved.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),PIN)
        plan=json.loads(raw)
        self.assertTrue(review(plan,DEMO/"clean")["matched"])
        result=review(plan,DEMO/"incremental")
        self.assertFalse(result["matched"])
        self.assertEqual(result["changed"],["barrel1.js"])

    def test_membership(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            (d/"a.js").write_bytes(b"1")
            plan={"javascript":snapshot(d)}
            (d/"a.js").unlink()
            (d/"other.js").write_bytes(b"1")
            result=review(plan,d)
            self.assertEqual(result["missing"],["a.js"])
            self.assertEqual(result["unexpected"],["other.js"])

    def test_cli(self):
        for name,code in (("clean",0),("incremental",1)):
            p=subprocess.run([sys.executable,"-S",str(HERE/"ts_emit_parity_receipt.py"),
                              str(DEMO/"approved.json"),str(DEMO/name),"--manifest-sha256",PIN],capture_output=True)
            self.assertEqual(p.returncode,code,p.stderr)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            review({"javascript":{"../escape.js":"0"*64}},DEMO/"clean")
