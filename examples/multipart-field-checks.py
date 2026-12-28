import json
import hashlib
import sys
import unittest
import subprocess
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from multipart_field_receipt import review,sha
class Checks(unittest.TestCase):
    def test_actual_go_cases(self):
        r=json.loads((Path(__file__).parent/"go-multipart-extra"/"observed.json").read_text())
        self.assertEqual(r["sdk"],"v4.16.1")
        files={"file":[hashlib.sha256(b"synthetic fixture bytes").hexdigest()]}
        for case in r["cases"]:
            if case["case"]=="mixed_256":
                self.assertTrue(case["all_missing_nonstring"]);self.assertEqual(case["attempts"],256);continue
            c={"schema":"handoffcut.multipart-fields.v1","fields":{k:[sha(v) for v in vs] for k,vs in case["expected_fields"].items()},"files":files}
            out=review(c,case["captured"])
            self.assertEqual(out["matched"],case["case"] in ["explicit_string_extra","explicit_known_field"])
            self.assertEqual(out["matched"],case["matched"])
    def test_exact_occurrences_and_files(self):
        p={"schema":"handoffcut.multipart-fields.v1","fields":{"model":[sha("a")],"label":[sha("x"),sha("y")]},"files":{"file":[sha("fixture")]}}
        obs={"fields":{"model":["a"],"label":["x","y"]},"files":p["files"]}
        self.assertTrue(review(p,obs)["matched"])
        for bad in [{**obs,"fields":{"model":["a","a"],"label":["x","y"]}},
                    {**obs,"fields":{"model":["a"],"label":["y","x"]}},
                    {**obs,"fields":{"model":["a"]}},
                    {**obs,"files":{"file":[sha("other")]}}]:
            self.assertFalse(review(p,bad)["matched"])
    def test_cli_contract_pin_and_duplicate_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            cpath=Path(d)/"contract.json";opath=Path(d)/"observed.json"
            b=json.dumps({"schema":"handoffcut.multipart-fields.v1","fields":{},"files":{}}).encode()
            cpath.write_bytes(b);opath.write_text('{"fields":{},"files":{}}')
            pin=hashlib.sha256(b).hexdigest()
            def run(h):
                return subprocess.run([sys.executable,"-S","-B",str(Path(__file__).resolve().parents[1]/"multipart_field_receipt.py"),str(cpath),str(opath),"--require-contract-sha256",h],capture_output=True,text=True)
            self.assertEqual(run(pin).returncode,0)
            self.assertEqual(run("0"*64).returncode,2)
            opath.write_text('{"fields":{"x":["fixture"]},"files":{}}')
            false=run(pin);self.assertEqual(false.returncode,1);self.assertNotIn("fixture",false.stdout)
            opath.write_text('{"fields":{"x":["1"],"x":["2"]},"files":{}}')
            self.assertEqual(run(pin).returncode,2)
if __name__=="__main__":unittest.main()
