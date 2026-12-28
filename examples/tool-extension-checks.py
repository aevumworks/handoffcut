import json
import hashlib
import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tool_extension_receipt import review,project
DATA=json.loads((Path(__file__).parent/"java-tool-extensions"/"observed-raw.json").read_text())
class Checks(unittest.TestCase):
    def test_actual_native_cases(self):
        out={}
        for c in DATA["cases"]:
            try:out[c["case"]]=review(c["chunks"],c["final"])["matched"]
            except ValueError:out[c["case"]]=None
        self.assertEqual(out,{"plain":True,"outer_only":False,"inner_only":False,"distinct_same_key":False,
            "late_extensions":False,"repeat_same_value":False,"conflicting_extension":None,"interleaved_choices":False})
    def test_exact_scope_and_typed_value(self):
        c=next(x for x in DATA["cases"] if x["case"]=="repeat_same_value")
        corrected=copy.deepcopy(c["final"])
        call=corrected["choices"][0]["message"]["tool_calls"][0]
        call["function"].pop("x_o");call["function"]["x_f"]=2
        self.assertTrue(review(c["chunks"],corrected)["matched"])
        call["x_o"]=True
        self.assertFalse(review(c["chunks"],corrected)["matched"])
    def test_conflicts_missing_terminal_and_cli_pin(self):
        c=next(x for x in DATA["cases"] if x["case"]=="conflicting_extension")
        with self.assertRaises(ValueError):project(c["chunks"])
        c=next(x for x in DATA["cases"] if x["case"]=="plain")
        with self.assertRaises(ValueError):project(c["chunks"][:-1])
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"chunks.json";q=Path(d)/"final.json"
            raw=json.dumps(c["chunks"]).encode();p.write_bytes(raw);q.write_text(json.dumps(c["final"]))
            pin=hashlib.sha256(raw).hexdigest()
            def run(h):return subprocess.run([sys.executable,"-S","-B",str(Path(__file__).resolve().parents[1]/"tool_extension_receipt.py"),str(p),str(q),"--require-chunks-sha256",h],capture_output=True)
            self.assertEqual(run(pin).returncode,0)
            self.assertEqual(run("0"*64).returncode,2)
            bad=copy.deepcopy(c["final"]);bad["choices"][0]["message"]["tool_calls"][0]["function"]["x_extra"]=1
            q.write_text(json.dumps(bad));self.assertEqual(run(pin).returncode,1)
if __name__=="__main__":unittest.main()
