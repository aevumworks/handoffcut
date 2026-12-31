import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tool_parameter_receipt import review


class ParameterReceiptTests(unittest.TestCase):
    def fixture(self):
        return {"properties":["wireName","optional"],"required":["wireName"],"probes":[
            {"id":"approved","status":"ok","value":"fictional"},
            {"id":"unknown","status":"error","value":None}]}

    def test_order_irrelevant_but_identity_required(self):
        a=self.fixture();b=copy.deepcopy(a)
        b["properties"].reverse();b["probes"].reverse()
        self.assertTrue(review(a,b)["matched"])
        b["probes"][1]["value"]="different"
        self.assertEqual(review(a,b)["different_probe_ids"],["approved"])
        b=copy.deepcopy(a);b["properties"][0]="internal";b["required"]=["internal"]
        r=review(a,b)
        self.assertEqual((r["missing_properties"],r["extra_properties"]),(["wireName"],["internal"]))

    def test_invalid(self):
        a=self.fixture()
        for kind in ("properties","required","probes"):
            b=copy.deepcopy(a);b[kind].append(b[kind][0])
            with self.assertRaises(ValueError):review(a,b)
        b=copy.deepcopy(a);b["required"]=["absent"]
        with self.assertRaises(ValueError):review(a,b)

    def test_captures(self):
        root=Path(__file__).parent
        for version,matches in (("129",5),("241",10)):
            cases=json.loads((root/f"tool-parameter-mcp{version}.json").read_text())["cases"]
            self.assertEqual(len(cases),16)
            self.assertEqual(sum(c["receipt"]["matched"] for c in cases),matches)
            for c in cases:
                self.assertEqual(review(c["approved"],c["actual"]),c["receipt"])
            self.assertEqual(sum(bool(c["receipt"]["missing_properties"] or c["receipt"]["extra_properties"]) for c in cases),6)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b=Path(tmp)/"approved.json",Path(tmp)/"observed.json"
            original=json.dumps(self.fixture()).encode()
            a.write_bytes(original)
            pin=hashlib.sha256(original).hexdigest()
            for status in (0,1,2):
                v=self.fixture()
                if status==1:v["probes"][0]["value"]="wrong"
                b.write_text(json.dumps(v),encoding="utf-8")
                before=a.read_bytes(),b.read_bytes()
                r=subprocess.run([sys.executable,"-S","-B","tool_parameter_receipt.py",str(a),str(b),
                                  "--require-approved-sha256",pin if status!=2 else "0"*64],capture_output=True)
                self.assertEqual(r.returncode,status,r.stderr)
                self.assertEqual((a.read_bytes(),b.read_bytes()),before)
