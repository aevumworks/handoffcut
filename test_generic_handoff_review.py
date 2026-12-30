import copy,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from generic_handoff_review import review
ROOT=Path(__file__).resolve().parent
PLAN=ROOT/"examples"/"generic-handoff-plan.json"
PIN="2731702b08440b9ccd0082470e9221d76e747df36cf03f99ee7bc34103fa7f46"
class GenericReviewTest(unittest.TestCase):
    def setUp(self):
        self.p=PLAN.read_bytes();self.c=json.loads((ROOT/"examples"/"generic-handoff-approved.json").read_bytes())
    def check(self,c):return review(self.p,PIN,json.dumps(c).encode())
    def test_native(self):
        for route,matches in (("default",0),("duck",0),("approved",10)):
            self.assertEqual(review(self.p,PIN,(ROOT/"examples"/f"generic-handoff-{route}.json").read_bytes())["matches"],matches)
    def test_wrong_wire(self):
        for modify in (lambda r:r["wire"].update(extra="synthetic"),lambda r:r["wire"].update(value=True),lambda r:r["wire"].pop("label"),lambda r:r["observed"].pop("label")):
            c=copy.deepcopy(self.c);modify(c["cases"][0]);self.assertEqual(self.check(c)["matches"],9)
    def test_invalid(self):
        for modify in (lambda c:c.update(plan_sha256="0"*64),lambda c:c["cases"].pop(),lambda c:c["cases"][0].update(accepted=False),lambda c:c["cases"][0]["observed"].update(extra=1)):
            c=copy.deepcopy(self.c);modify(c)
            with self.assertRaises(ValueError):self.check(c)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            candidate=Path(d)/"capture.json"
            for code,change in ((1,lambda c:None),(2,lambda c:c["cases"].pop())):
                c=copy.deepcopy(self.c);change(c);candidate.write_text(json.dumps(c))
                r=subprocess.run([sys.executable,"-S","-B",str(ROOT/"generic_handoff_review.py"),str(PLAN),str(candidate),"--require-plan-sha256",PIN],capture_output=True,text=True)
                self.assertEqual(r.returncode,code,r.stderr)
            one=json.loads(self.p);one["cases"]=one["cases"][:1];p=json.dumps(one).encode()
            from generic_handoff_review import sha
            c=copy.deepcopy(self.c);c["cases"]=c["cases"][:1];c["plan_sha256"]=sha(p)
            candidate.write_text(json.dumps(c));plan=Path(d)/"plan.json";plan.write_bytes(p)
            r=subprocess.run([sys.executable,"-S","-B",str(ROOT/"generic_handoff_review.py"),str(plan),str(candidate),"--require-plan-sha256",sha(p)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
