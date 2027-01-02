import copy,json,subprocess,sys,tempfile,unittest,hashlib
from pathlib import Path
from a2a_artifact_stage import stage,Rejected
ROOT=Path(__file__).parent
DATA=json.loads((ROOT/"a2a-artifact-stream-observed.json").read_text())
PLAN=dict(task_id=DATA["plan"]["task_id"],context_id=DATA["plan"]["context_id"],artifacts={a:[s for ch in chunks for s in ch] for a,chunks in DATA["plan"]["artifacts"].items()})
class StageTests(unittest.TestCase):
    def test_prior_native_captures(self):
        for row in DATA["observations"]:
            events=row["capture"]["events"]
            if row["report"]["accepted"]:self.assertEqual(stage(PLAN,events)["artifacts"],PLAN["artifacts"])
            else:
                with self.assertRaises(Rejected):stage(PLAN,events)
    def test_different_grouping(self):
        events=[dict(task_id="task",context_id="context",artifact_id=a,append=False,last_chunk=True,parts=parts) for a,parts in PLAN["artifacts"].items()]
        self.assertEqual(stage(PLAN,events)["artifacts"],PLAN["artifacts"])
    def test_no_early_return(self):
        events=DATA["observations"][0]["capture"]["events"]
        def broken():
            yield from events
            raise OSError("fictional source read failure")
        with self.assertRaises(OSError):stage(PLAN,broken())
    def test_exact_part_identity(self):
        p=dict(task_id="t",context_id="c",artifacts={"a":["a","b"]})
        e=dict(task_id="t",context_id="c",artifact_id="a",append=False,last_chunk=True,parts=["ab"])
        with self.assertRaises(Rejected):stage(p,[e])
    def test_cli_no_partial_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"plan";e=Path(d)/"stream"
            p.write_bytes(json.dumps(PLAN).encode());pin=hashlib.sha256(p.read_bytes()).hexdigest()
            rows=DATA["observations"][0]["capture"]["events"]
            def run(events,sha):
                e.write_bytes(b"".join(json.dumps(r).encode()+b"\n" for r in events))
                result=subprocess.run([sys.executable,"-S",str(ROOT/"a2a_artifact_stage.py"),str(p),str(e),"--sha256",sha],capture_output=True)
                return result.returncode,json.loads(result.stdout)
            code,report=run(rows,pin);self.assertEqual(code,0);self.assertIn("snapshot",report)
            for items in (rows[:-1],rows+[rows[-1]]):
                code,report=run(items,pin);self.assertEqual(code,1);self.assertNotIn("snapshot",report)
            code,report=run(rows,"0"*64);self.assertEqual(code,2);self.assertNotIn("snapshot",report)
if __name__=="__main__":unittest.main()
