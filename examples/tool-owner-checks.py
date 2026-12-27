"""Independent read-only tool ownership receipt controls."""
import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tool_owner_receipt import digest,review


def fixture():
    p={"choices":[0,1],"calls":[
        {"choice":0,"tool":0,"id":"secret_a","name":"query","arguments_sha256":digest('{"id":1}')},
        {"choice":0,"tool":1,"id":"secret_b","name":"query","arguments_sha256":digest('{"id":2}')},
        {"choice":1,"tool":0,"id":"secret_c","name":"query","arguments_sha256":digest('{"id":3}')}]}
    def start(c,t,ident):return {"kind":"delta","choice":c,"tool":t,"id":ident,"name":"query","fragment":'{"id":'}
    def finish(c,t,n):return {"kind":"delta","choice":c,"tool":t,"id":None,"name":None,"fragment":str(n)+"}"}
    events=[start(0,0,"secret_a"),start(1,0,"secret_c"),start(0,1,"secret_b"),
            finish(0,1,2),finish(1,0,3),finish(0,0,1),
            {"kind":"finish","choice":0,"reason":"tool_calls"},{"kind":"finish","choice":1,"reason":"tool_calls"}]
    return p,events


class OwnerTests(unittest.TestCase):
    def test_scoped_interleaving_and_projection_mismatch(self):
        p,e=fixture()
        self.assertTrue(review(p,e)["matched"])
        for changed in (e[:-1],e[:6]+[e[6],e[6],e[7]],e[:6]+[e[6],e[1],e[7]],e[1:]):
            self.assertFalse(review(p,changed)["matched"])
        swapped=copy.deepcopy(e);swapped[3]["tool"]=0
        self.assertFalse(review(p,swapped)["matched"])
        wrong=copy.deepcopy(e);wrong[-1]["reason"]="length"
        self.assertEqual(review(p,wrong)["problems"],{"wrong_finish_reason":1})
        bad=copy.deepcopy(p);bad["calls"][1]["id"]=bad["calls"][0]["id"]
        with self.assertRaises(ValueError):review(bad,e)

    def test_explicit_name_policy_preserves_independent_owner_boundaries(self):
        p,e=fixture()
        later=copy.deepcopy(e)
        later[5]["name"]="ery"
        later[0]["name"]="qu"
        self.assertFalse(review(p,later)["matched"])  # legacy stays strict
        p["calls"][0]["name_policy"]="append"
        self.assertTrue(review(p,later)["matched"])
        later[5]["id"]="secret_a"
        self.assertFalse(review(p,later)["matched"])  # repeated ID still rejected
        later[5]["id"]=None
        p["calls"][0]["name_policy"]="stable"
        self.assertFalse(review(p,later)["matched"])
        later[0]["name"]=later[5]["name"]="query"
        self.assertTrue(review(p,later)["matched"])
        later[5]["name"]="wrong"
        self.assertFalse(review(p,later)["matched"])
        for field in ("name_policy","name"):
            invalid=copy.deepcopy(p);invalid["calls"][0][field]="invalid policy with spaces"
            with self.assertRaises(ValueError):review(invalid,e)
        many=copy.deepcopy(e)
        many[1:1]=[{"kind":"delta","choice":0,"tool":0,"id":None,"name":"query","fragment":""}
                   for _ in range(64)]
        with self.assertRaises(ValueError):review(p,many)

    def test_read_only_redacted_cli_and_duplicate_input(self):
        p,e=fixture()
        with TemporaryDirectory() as tmp:
            a=Path(tmp)/"approved.json";b=Path(tmp)/"events.json"
            a.write_text(json.dumps(p));b.write_text(json.dumps(e))
            original=(a.read_bytes(),b.read_bytes())
            cmd=[sys.executable,str(ROOT/"tool_owner_receipt.py"),str(a),str(b)]
            r=subprocess.run(cmd,capture_output=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertNotIn(b"secret_",r.stdout+r.stderr)
            self.assertEqual(original,(a.read_bytes(),b.read_bytes()))
            b.write_text(json.dumps(e[:-1]))
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            b.write_text('[{"kind":"finish","choice":0,"choice":1,"reason":"tool_calls"}]')
            r=subprocess.run(cmd,capture_output=True)
            self.assertEqual(r.returncode,2);self.assertEqual(r.stdout,b"")


if __name__=="__main__":unittest.main(verbosity=2)
