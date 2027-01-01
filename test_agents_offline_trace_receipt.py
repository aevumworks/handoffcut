import copy,json,unittest
from pathlib import Path
from agents_offline_trace_receipt import review,roster

class Tests(unittest.TestCase):
    def fixture(self):
        return [dict(mode=a,mechanism=b,proxy=c,status="pass",model_calls=1,network_attempts=0,exporter_initializations=0) for a,b,c in roster()]
    def test_independent_completion_and_transport(self):
        rows=self.fixture();self.assertTrue(review(rows)["matched"])
        rows[0]["exporter_initializations"]=1;rows[1]["model_calls"]=0;rows[2]["network_attempts"]=1
        r=review(rows);self.assertFalse(r["matched"]);self.assertEqual(len(r["completion_mismatches"]),1);self.assertEqual(len(r["network_attempt_cases"]),1);self.assertEqual(len(r["exporter_init_cases"]),1)
    def test_missing_duplicate_and_invalid(self):
        rows=self.fixture()
        with self.assertRaises(ValueError):review(rows[:-1])
        with self.assertRaises(ValueError):review(rows[:-1]+[rows[0]])
        rows[0]["model_calls"]=True
        with self.assertRaises(ValueError):review(rows)
    def test_observed_fixture(self):
        rows=json.loads(Path(__file__).with_name("agents-offline-trace-0300-observed.json").read_text())
        r=review(rows);self.assertTrue(r["no_network_attempts"]);self.assertFalse(r["no_unused_exporter_init"])
if __name__=="__main__":unittest.main()
