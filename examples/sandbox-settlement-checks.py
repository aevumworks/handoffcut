import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sandbox_settlement_receipt import review

class Checks(unittest.TestCase):
    def test_strict_pause_and_explicit_fallback(self):
        c={"schema":"handoffcut.sandbox-settlement.v1","resource_id":"fixture",
           "allowed_terminal_states":["paused"]}
        o={"resource_id":"fixture","state":"paused","verified_after_attempt":True}
        self.assertTrue(review(c,o)["matched"])
        self.assertFalse(review(c,{**o,"state":"terminated"})["matched"])
        self.assertTrue(review({**c,"allowed_terminal_states":["paused","terminated"]},{**o,"state":"terminated"})["matched"])
        for v in [{**o,"state":"running"},{**o,"state":"unknown"},{**o,"resource_id":"other"},{**o,"verified_after_attempt":False}]:
            self.assertFalse(review(c,v)["matched"])
    def test_ambiguous_input(self):
        c={"schema":"handoffcut.sandbox-settlement.v1","resource_id":"fixture","allowed_terminal_states":["terminated"]}
        o={"resource_id":"fixture","state":"terminated","verified_after_attempt":True}
        for bad in [{**c,"allowed_terminal_states":[]},{**c,"allowed_terminal_states":["running"]},{**c,"allowed_terminal_states":["paused","paused"]}]:
            with self.assertRaises(ValueError):review(bad,o)
        with self.assertRaises(ValueError):review(c,{**o,"verified_after_attempt":1})
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            c=Path(d)/"c.json";o=Path(d)/"o.json"
            b=json.dumps({"schema":"handoffcut.sandbox-settlement.v1","resource_id":"fixture","allowed_terminal_states":["terminated"]}).encode()
            c.write_bytes(b);pin=hashlib.sha256(b).hexdigest()
            o.write_text('{"resource_id":"fixture","state":"terminated","verified_after_attempt":true}')
            def run(p):
                return subprocess.run([sys.executable,"-S","-B",str(Path(__file__).resolve().parents[1]/"sandbox_settlement_receipt.py"),str(c),str(o),"--require-contract-sha256",p],capture_output=True,text=True)
            self.assertEqual(run(pin).returncode,0)
            self.assertEqual(run("0"*64).returncode,2)
            o.write_text('{"resource_id":"fixture","state":"terminated","state":"paused","verified_after_attempt":true}')
            self.assertEqual(run(pin).returncode,2)
            o.write_text('{"resource_id":"fixture","state":"paused","verified_after_attempt":true}')
            self.assertEqual(run(pin).returncode,1)
if __name__=="__main__":unittest.main()
