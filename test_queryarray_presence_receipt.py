import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from queryarray_presence_receipt import review

ROOT=Path(__file__).resolve().parent
class QueryArrayTest(unittest.TestCase):
    def test_captured(self):
        rows=json.loads((ROOT/"queryarray-presence-observed.json").read_text())["cases"]
        self.assertEqual(len(rows),44)
        bad=[]
        for r in rows:
            a=review({"name":"a","format":r["format"],"values":r["values"]},r["wire"])
            self.assertEqual(a["match"],r["match"])
            if not a["match"]:bad.append(r["format"])
        self.assertEqual(bad,["comma"]*3)
    def test_form(self):
        for fmt,wire in (("comma","a="),("repeat","a="),("brackets","a%5B%5D="),("indices","a%5B2%5D=")):
            self.assertTrue(review({"name":"a","format":fmt,"values":[""]},wire)["match"])
        self.assertFalse(review({"name":"a","format":"indices","values":[""]},"a%5Bfoo%5D=")["match"])
        self.assertFalse(review({"name":"a","format":"brackets","values":[""]},"a=")["match"])
        self.assertTrue(review({"name":"a","format":"comma","values":[]},"ab=hello")["match"])
        with self.assertRaises(ValueError):review({"name":"a","format":"comma","values":[]},"a=%zz")
    def test_cli(self):
        with tempfile.TemporaryDirectory() as td:
            plan=Path(td)/"plan.json";query=Path(td)/"query.txt"
            plan.write_text('{"name":"a","format":"comma","values":[]}')
            pin=hashlib.sha256(plan.read_bytes()).hexdigest()
            for wire,digest,code in (("",""+pin,0),("a=",pin,1),("", "0"*64,2)):
                query.write_text(wire)
                r=subprocess.run([sys.executable,"-S","-B",str(ROOT/"queryarray_presence_receipt.py"),str(plan),str(query),"--require-plan-sha256",digest],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
