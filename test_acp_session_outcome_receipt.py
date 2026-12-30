import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from acp_session_outcome_receipt import review

class ACPTests(unittest.TestCase):
    def test_native_capture_category_differences(self):
        root=Path(__file__).parent;plan=root/"examples/acp-session-outcome-plan.json"
        observed=root/"examples/acp-session-outcome-observed.json"
        raw=plan.read_bytes();pin=hashlib.sha256(raw).hexdigest()
        p=json.loads(raw);o=json.loads(observed.read_bytes())
        r=review(p,o)
        self.assertEqual(r["changed"],[{"id":1,"expected":-32002,"received":-32603},
                                       {"id":4,"expected":-32603,"received":-32002}])
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"observed.json"
            for rows,code,digest in [(o,1,pin),(p,0,pin),({"responses":p["responses"][:-1]},1,pin),(p,2,"0"*64)]:
                out.write_text(json.dumps(rows),encoding="utf8")
                proc=subprocess.run([sys.executable,"-O","-S","-B",str(root/"acp_session_outcome_receipt.py"),
                                     str(plan),str(out),"--require-plan-sha256",digest],capture_output=True,timeout=10)
                self.assertEqual(proc.returncode,code,proc.stderr)
                if code!=2:self.assertFalse(json.loads(proc.stdout)["retry_authorized"])
