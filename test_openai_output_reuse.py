import json,unittest
from pathlib import Path
from a2a_value_receipt import differences
class ReuseTests(unittest.TestCase):
    def test_native_captures(self):
        for tag in ("376","377"):
            d=json.loads((Path(__file__).parent/f"openai-reuse-{tag}-observed.json").read_text())
            for r in d["observations"]:
                diffs=differences(d["approved"],r["actual"])
                self.assertEqual(json.loads(json.dumps(diffs)),r["differences"])
                self.assertEqual(not diffs,r["mode"]=="direct")
if __name__=="__main__":unittest.main()
