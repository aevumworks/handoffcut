import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from session_branch_receipt import expected,assess

ITEMS=[{"role":"user","content":"a"},{"role":"assistant","content":"b"},{"role":"user","content":"c"}]


class SessionBranchReceiptTests(unittest.TestCase):
    def test_independent_parent_and_prefix(self):
        contract=expected("main","child",2,ITEMS)
        obs={"parent_before":"main","source_before":ITEMS,"requested_turn":2,
             "child_after":"child","child_items":ITEMS[:2],"source_after":ITEMS,"returned":True}
        self.assertTrue(assess(contract,obs)["matched"])
        self.assertEqual(assess(contract,dict(obs,parent_before="other"))["reasons"],["wrong_parent"])
        bad=dict(obs,child_items=[ITEMS[0],{"role":"assistant","content":"wrong"}])
        self.assertIn("prefix_differs",assess(contract,bad)["reasons"])
        self.assertIn("source_not_preserved",assess(contract,dict(obs,source_after=[]))["reasons"])
        self.assertIn("target_unavailable",assess(contract,dict(obs,source_before=ITEMS[:2]))["reasons"])
        with self.assertRaises(ValueError):
            expected("main","child",True,ITEMS)

    def test_pinned_cli(self):
        c=expected("main","child",2,ITEMS)
        o={"parent_before":"main","source_before":ITEMS,"requested_turn":2,
             "child_after":"child","child_items":ITEMS[:2],"source_after":ITEMS,"returned":True}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);a=path/"approval.json";b=path/"observed.json"
            a.write_bytes(json.dumps(c).encode());pin=hashlib.sha256(a.read_bytes()).hexdigest()
            def run(p):
                return subprocess.run([sys.executable,"-S","-B",
                    str(Path(__file__).with_name("session_branch_receipt.py")),str(a),str(b),
                    "--require-contract-sha256",p],capture_output=True)
            b.write_bytes(json.dumps(o).encode())
            self.assertEqual(run(pin).returncode,0)
            self.assertEqual(run("0"*64).returncode,2)
            b.write_bytes(json.dumps(dict(o,parent_before="wrong")).encode())
            self.assertEqual(run(pin).returncode,1)
