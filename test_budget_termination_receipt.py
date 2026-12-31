import unittest
from budget_termination_receipt import review


class BudgetTermination(unittest.TestCase):
    def test_chat_mixed_choice_roster(self):
        r=review({"kind":"chat","choices":[{"index":9,"finish_reason":"length"},{"index":1,"finish_reason":"stop"},
                                          {"index":2,"finish_reason":"content_filter"},{"index":0,"finish_reason":"tool_calls"}]})
        self.assertEqual(r["budget_limited"],[9])
        self.assertEqual(r["normal_stop"],[1])
        self.assertEqual(r["content_filtered"],[2])
        self.assertEqual(r["other"],[0])
        self.assertFalse(r["content_accepted"])
        self.assertFalse(r["retry_authorized"])
    def test_responses_required_status(self):
        for status in ("incomplete","completed","failed","queued","cancelled",None):
            r=review({"kind":"responses","status":status,"incomplete_reason":"max_output_tokens"})
            self.assertEqual(r["budget_limited"],[0] if status=="incomplete" else [])
            self.assertEqual(r["contradictory"],status!="incomplete")
        self.assertEqual(review({"kind":"responses","status":"incomplete","incomplete_reason":None})["other"],[0])
        self.assertEqual(review({"kind":"responses","status":"incomplete","incomplete_reason":"content_filter"})["content_filtered"],[0])
    def test_invalid_duplicate_choice(self):
        c={"index":0,"finish_reason":"length"}
        with self.assertRaises(ValueError):review({"kind":"chat","choices":[c,c]})
        with self.assertRaises(ValueError):review({"kind":"chat","choices":[]})

    def test_cli_is_diagnostic(self):
        import json,subprocess,sys,tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"capture.json"
            path.write_text(json.dumps({"kind":"responses","status":"incomplete","incomplete_reason":"max_output_tokens"}))
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("budget_termination_receipt.py")),str(path)]
            r=subprocess.run(cmd,capture_output=True)
            self.assertEqual(r.returncode,0)
            self.assertEqual(json.loads(r.stdout)["budget_limited"],[0])
            path.write_text('{"kind":"responses","status":"completed","status":"incomplete","incomplete_reason":null}')
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
