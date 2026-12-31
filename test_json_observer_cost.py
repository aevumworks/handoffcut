import json
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent
class ObserverCostTest(unittest.TestCase):
    def test_record(self):
        r=json.loads((ROOT/"json-observer-cost-observed.json").read_text())
        self.assertEqual(r["sdk"],"7.83.0")
        self.assertEqual([x["items"] for x in r["rows"]],[16,128,512])
        for x in r["rows"]:
            self.assertEqual(x["observed_calls"],150)
            self.assertEqual(x["observer_callbacks"],150*(8*x["items"]+4))
            self.assertEqual(len(x["encoded_sha256"]),64)
            self.assertTrue(all(v>0 for v in x["median_ms"].values()))
