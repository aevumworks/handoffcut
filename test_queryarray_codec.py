import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qsl
from queryarray_codec import encode,verify
ROOT=Path(__file__).resolve().parent
class QueryCodecTest(unittest.TestCase):
    def test_controls(self):
        for fmt in ("comma","repeat","brackets","indices"):
            p={"name":"item","format":fmt,"values":[]}
            self.assertEqual(encode(p),"")
            self.assertTrue(verify(p,"")["match"])
        p={"name":"item","format":"indices","values":[None,"",False,"猫"]}
        self.assertEqual(parse_qsl(encode(p),keep_blank_values=True),
                         [("item[1]",""),("item[2]","false"),("item[3]","猫")])
        self.assertFalse(verify(p,"item%5B0%5D=&item%5B2%5D=false&item%5B3%5D=%E7%8C%AB")["match"])
    def test_ambiguity(self):
        p={"name":"item","format":"comma","values":["a,b"]}
        with self.assertRaises(ValueError):encode(p)
        p["format"]="repeat"
        self.assertEqual(parse_qsl(encode(p),keep_blank_values=True),[("item","a,b")])
        self.assertFalse(verify(p,encode(p)+"&extra=1")["match"])
        p["format"]="comma";p["values"]=["",None,"x"]
        self.assertEqual(parse_qsl(encode(p),keep_blank_values=True),[("item",",x")])
    def test_captured(self):
        r=json.loads((ROOT/"queryarray-codec-observed.json").read_text())["cases"]
        self.assertEqual(sum(x["native_calls"] for x in r),1600)
        self.assertEqual(sum(x["codec_match"] for x in r),1459)
        self.assertEqual(sum(x["native_match"] for x in r),1455)
        self.assertEqual(sum(x["ambiguous_refused"] for x in r),141)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as td:
            plan=Path(td)/"plan.json";query=Path(td)/"query.txt"
            plan.write_text('{"name":"item","format":"comma","values":[]}')
            pin=hashlib.sha256(plan.read_bytes()).hexdigest()
            cmd=[sys.executable,"-S","-B",str(ROOT/"queryarray_codec.py"),str(plan),"--require-plan-sha256",pin]
            r=subprocess.run(cmd,capture_output=True)
            self.assertEqual((r.returncode,r.stdout),(0,b""))
            for wire,code in (("",0),("item=",1)):
                query.write_text(wire)
                r=subprocess.run(cmd+["--verify",str(query)],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)
