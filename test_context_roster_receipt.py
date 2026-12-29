import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from context_roster_receipt import review,sha

def enc(x):return json.dumps({"files":x},sort_keys=True).encode()

class ContextRosterTests(unittest.TestCase):
    def setUp(self):
        self.files=[{"path":k,"sha256":sha(v)} for k,v in (
            ("GEMINI.md",b"fictional root"),("a.md",b"same"),("b.md",b"same"),("nested/c.md",b"other"))]
        self.raw=enc(self.files);self.pin=sha(self.raw)
    def test_same_membership_and_payload_does_not_prove_order(self):
        self.assertTrue(review(self.raw,self.raw,self.pin)["matched"])
        r=review(self.raw,enc([self.files[0],self.files[2],self.files[1],self.files[3]]),self.pin)
        self.assertFalse(r["matched"]);self.assertTrue(r["membership_matched"]);self.assertTrue(r["content_matched"])
        self.assertFalse(r["ordered_paths_matched"]);self.assertFalse(r["execution_authorized"])
        changed=[dict(x) for x in self.files];changed[1]["sha256"]=sha(b"changed")
        r=review(self.raw,enc(changed),self.pin)
        self.assertEqual(r["changed_paths"],["a.md"]);self.assertTrue(r["ordered_paths_matched"])
        r=review(self.raw,enc(self.files[:2]+[dict(self.files[2],path="extra.md")]),self.pin)
        self.assertEqual(r["missing_paths"],["b.md","nested/c.md"]);self.assertEqual(r["extra_paths"],["extra.md"])
        self.assertFalse(r["ordered_paths_matched"])
    def test_invalid_rosters(self):
        for bad in (self.files+[self.files[0]], [{"path":"../other.md","sha256":"0"*64}],
                    [{"path":"a.md","sha256":True}]):
            with self.assertRaises(ValueError):review(self.raw,enc(bad),self.pin)
        with self.assertRaises(ValueError):review(self.raw,self.raw,"0"*64)
        with self.assertRaises(ValueError):review(enc([]),enc([]),sha(enc([])))
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/"a.json",Path(d)/"b.json"
            a.write_bytes(self.raw);b.write_bytes(self.raw)
            cmd=[sys.executable,"-S","-B","context_roster_receipt.py",str(a),str(b),"--require-approved-sha256",self.pin]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            b.write_bytes(enc(self.files[::-1]))
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            b.write_bytes(b'{"files":[],"files":[]}')
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            self.assertEqual(a.read_bytes(),self.raw)
