import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from snapshot_option_receipt import review

class SnapshotOptionTests(unittest.TestCase):
    def test_pinned_selector_capture_and_cli(self):
        root=Path(__file__).parent
        plan=root/"examples/snapshot-option-plan.json";obs=root/"examples/snapshot-option-observed.json"
        raw=plan.read_bytes();pin=hashlib.sha256(raw).hexdigest()
        p,o=json.loads(raw),json.loads(obs.read_bytes())
        r=review(p,o)
        self.assertEqual(len(p["cases"]),64)
        self.assertEqual(len(r["backend_changed"]),10)
        self.assertEqual(len(r["origin_changed"]),15)
        self.assertIn("absent/absent/remote",r["backend_changed"])
        self.assertIn("absent/local/remote",r["origin_changed"])
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/"o.json"
            for observed,digest,code in [(o,pin,1),(p,pin,0),(dict(cases=p["cases"][:-1]),pin,1),(p,"0"*64,2)]:
                f.write_text(json.dumps(observed),encoding="utf8")
                proc=subprocess.run([sys.executable,"-O","-S","-B",str(root/"snapshot_option_receipt.py"),str(plan),str(f),"--require-plan-sha256",digest],capture_output=True,timeout=10)
                self.assertEqual(proc.returncode,code,proc.stderr)
                if code!=2:
                    self.assertFalse(json.loads(proc.stdout)["snapshot_storage_proven"])
                    self.assertFalse(json.loads(proc.stdout)["dispatch_authorized"])
