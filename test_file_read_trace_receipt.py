import hashlib,io,json,random,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from file_read_trace_receipt import expected,review
class ReadTraceTest(unittest.TestCase):
    def test_seeded_native_memory_oracle(self):
        r=random.Random(1526)
        for mode in ("text","bytes"):
            for _ in range(600):
                text="".join(r.choice("ab\r\né中🙂") for i in range(r.randrange(30)))
                data=text if mode=="text" else text.encode()
                ops=[[r.choice(["read","readline"]),r.choice([-1,0,1,2,5,12])] for i in range(r.randrange(1,15))]
                handle=io.StringIO(data,newline="") if mode=="text" else io.BytesIO(data)
                actual=[getattr(handle,op)(size) for op,size in ops]
                plan={"mode":mode,"data":data.hex() if mode=="bytes" else data,"operations":ops}
                if mode=="bytes":actual=[x.hex() for x in actual]
                self.assertEqual(expected(plan),actual)
                self.assertTrue(review(plan,actual)["matched"])
    def test_same_total_wrong_boundary(self):
        plan={"mode":"text","data":"alpha\nbeta\n","operations":[["readline",2],["read",-1]]}
        a=expected(plan)
        b=["alpha\n","beta\n"]
        actual=review(plan,b)
        self.assertEqual(actual["expected_units"],actual["observed_units"])
        self.assertEqual(actual["first_difference"],0)
        self.assertFalse(actual["matched"])
        self.assertFalse(review(plan,a[:1])["matched"])
        self.assertFalse(review(plan,a+[""])["matched"])
        with self.assertRaises(ValueError):expected({"mode":"bytes","data":"A0","operations":[]})
    def test_cli(self):
        with TemporaryDirectory() as d:
            a=Path(d)/"plan.json";b=Path(d)/"actual.json"
            a.write_text(json.dumps({"mode":"text","data":"abc\n","operations":[["readline",1],["read",-1]]}))
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("file_read_trace_receipt.py")),str(a),str(b),"--require-plan-sha256"]
            for result,status in [(["a","bc\n"],0),(["abc\n",""],1),([5],2)]:
                b.write_text(json.dumps(result))
                self.assertEqual(subprocess.run(cmd+[pin],capture_output=True).returncode,status)
            self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
    def test_pinned_native_trace_roster(self):
        for tag,pin in [("312","17a80bbc32c2fb355ec32a818f2a797addc6d8e4abb21ddeff43126c8bf867ba"),
                        ("313","1e14b616217aa32789a3895a21c4cbe0421b2cd1146c9999d8db6f8dbc482128")]:
            raw=Path(__file__).with_name(f"file-read-trace-{tag}-observed.json").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),pin)
            rows=json.loads(raw)["rows"]
            self.assertEqual(len(rows),60)
            self.assertEqual(sum(not x["matched"] for x in rows),35)
            self.assertTrue(all(x["matched"]==(x["real"]==x["mock"]) for x in rows))
