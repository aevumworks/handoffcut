import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from markdown_json_envelope import encode,decode
ROOT=Path(__file__).resolve().parent
class EnvelopeTest(unittest.TestCase):
    def test_exact(self):
        sources=[b'{"x":9007199254740993,"v":1.000e-20}',b'{"a,b":"`````","a":null}\n',b' [true,null,false]  ']
        for raw in sources:
            pin=hashlib.sha256(raw).hexdigest()
            wire=encode(raw)
            self.assertEqual(decode(wire,pin),raw)
            with self.assertRaises(ValueError):decode(wire+b"extra",pin)
            with self.assertRaises(ValueError):decode(wire,"0"*64)
    def test_invalid(self):
        for raw in (b'{"x":0,"x":1}',b'{"n":NaN}',b'{"x":2}\r\n',b'\xff'):
            with self.assertRaises(ValueError):encode(raw)
    def test_capture(self):
        rows=json.loads((ROOT/"markdown-json-envelope-observed.json").read_text())["cases"]
        self.assertEqual(len(rows),69)
        self.assertTrue(all(x["roundtrip"] and x["fences"]==1 and x["literal_content_matches"] for x in rows))
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/"source.json";o=d/"delivery.md"
            raw=b' {"a,b":1,"a":2,"b":3} \n';p.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            cmd=[sys.executable,"-S","-B",str(ROOT/"markdown_json_envelope.py")]
            r=subprocess.run(cmd+[str(p),"--require-source-sha256",pin],capture_output=True)
            self.assertEqual(r.returncode,0);o.write_bytes(r.stdout)
            t=subprocess.run(cmd+[str(o),"--decode","--require-source-sha256",pin],capture_output=True)
            self.assertEqual((t.returncode,t.stdout),(0,raw))
