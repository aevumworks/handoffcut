import copy,json,unittest
from pathlib import Path
from a2a_artifact_stream_receipt import review
DATA=json.loads((Path(__file__).parent/"a2a-artifact-stream-observed.json").read_text())
class ReceiptTests(unittest.TestCase):
    def test_replay(self):
        for r in DATA["observations"]:
            self.assertEqual(review(DATA["plan"],r["capture"]),r["report"])
        self.assertEqual(sum(r["report"]["accepted"] for r in DATA["observations"]),2)
    def test_snapshot_swapped(self):
        capture=copy.deepcopy(DATA["observations"][0]["capture"])
        capture["snapshot"]["a"],capture["snapshot"]["b"]=capture["snapshot"]["b"],capture["snapshot"]["a"]
        self.assertFalse(review(DATA["plan"],capture)["accepted"])
    def test_bool_not_string(self):
        capture=copy.deepcopy(DATA["observations"][0]["capture"]);capture["events"][0]["append"]="false"
        with self.assertRaises(ValueError):review(DATA["plan"],capture)
if __name__=="__main__":unittest.main()
