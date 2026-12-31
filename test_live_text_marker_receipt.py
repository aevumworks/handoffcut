import hashlib,json
from pathlib import Path
import subprocess,sys,tempfile,unittest
from live_text_marker_receipt import review

P={"declared_names":["demo_lookup","other"]}
def event(text=None,calls=None,done=False,cut=False):
    return {"output_fragment":text,"structured_names":calls or [],"turn_complete":done,"interrupted":cut}

class MarkerTests(unittest.TestCase):
    def test_fragments_and_event_distinction(self):
        s="call:demo_lookup{invented}"
        for i in range(len(s)+1):
            r=review(P,[event(s[:i]),event(s[i:])])
            self.assertTrue(r["possible_text_only_marker"])
            self.assertFalse(r["turn_complete"])
            self.assertFalse(r["tool_execution_verified"])
            r=review(P,[event(s[:i]),event(s[i:],["demo_lookup"],True)])
            self.assertFalse(r["possible_text_only_marker"])
            self.assertTrue(r["turn_complete"])
        self.assertTrue(review(P,[event(s,["other"],True)])["possible_text_only_marker"])
        unnamed=review(P,[event(s,[None],True)])
        self.assertTrue(unnamed["possible_text_only_marker"])
        self.assertEqual(unnamed["unknown_structured_name_events"],1)
        self.assertFalse(review(P,[event("call:unknown{example}",[],True)])["possible_text_only_marker"])
        self.assertFalse(review(P,[event("mycall:demo_lookup{literal}",[],True)])["possible_text_only_marker"])

    def test_explicit_capture_boundaries_and_no_raw_text(self):
        r=review(P,[event("call:demo_lookup{invented-private-placeholder}",cut=True),event(done=True)])
        self.assertTrue(r["interrupted"])
        self.assertNotIn("invented-private-placeholder",json.dumps(r))
        self.assertNotIn("demo_lookup",json.dumps(r))
        with self.assertRaises(ValueError):review(P,[event(done=True),event("late")])
        with self.assertRaises(ValueError):review({"declared_names":["other","other"]},[event()])

    def test_cli_pin(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"plan.json";o=Path(d)/"events.json";raw=json.dumps(P).encode();p.write_bytes(raw)
            o.write_text(json.dumps([event("call:other{example}",done=True)]))
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("live_text_marker_receipt.py")),str(p),str(o),
                 "--plan-sha256",hashlib.sha256(raw).hexdigest()]
            r=subprocess.run(cmd,capture_output=True)
            self.assertEqual(r.returncode,0)
            self.assertTrue(json.loads(r.stdout)["possible_text_only_marker"])
            cmd[-1]="0"*64
            r=subprocess.run(cmd,capture_output=True)
            self.assertEqual((r.returncode,r.stdout),(2,b""))
