import json
from pathlib import Path
import unittest
from mixed_image_wire_receipt import review_mixed

class MixedWireTests(unittest.TestCase):
    def test_captured_cases(self):
        rows=json.loads((Path(__file__).resolve().parent/"mixed-image-wire-observed.json").read_bytes())["cases"]
        self.assertEqual(len(rows),6)
        self.assertEqual([r["case"] for r in rows if r["matched"]],["exact"])
        wrong=next(r for r in rows if r["case"]=="wrong_label")
        self.assertEqual(wrong["differences"],[{"field":"text","ordinal":0},{"field":"text","ordinal":2}])
    def test_literal_and_unsupported(self):
        approved=[("text","图 A"),("text","图 B")]
        body={"contents":[{"role":"user","parts":[{"text":"图 A"},{"text":"图 B"}]}]}
        self.assertTrue(review_mixed(approved,body)["matched"])
        body["contents"][0]["parts"][1]={"fileData":{"fileUri":"https://fixture.invalid/a.png"}}
        self.assertEqual(review_mixed(approved,body)["status"],"unavailable")
