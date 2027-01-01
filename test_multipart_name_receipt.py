import hashlib
import json
from pathlib import Path
import unittest
from multipart_name_receipt import compile_aliases,review

HERE=Path(__file__).resolve().parent
DEMO=HERE/"examples/multipart-name-demo"


class MultipartNameTests(unittest.TestCase):
    def test_native(self):
        x=json.loads((HERE/"multipart-name-observed.json").read_bytes())
        for method,record in x["results"].items():
            a=review(record["plan"],record["observed"])
            self.assertEqual(a,record["receipt"])
            self.assertEqual(a["matched"],method.startswith("alias"))
            if method.startswith("direct"):
                self.assertEqual(a["collision_ids"],[["row-05","row-06"]])
                self.assertEqual(a["mismatch"],{"row-05":["wire_name"]})

    def test_deterministic_alias(self):
        source={"z":{"source_name":"same.jsonl","sha256":"a"*64,"media_type":"application/jsonl"},
                "a":{"source_name":"same.jsonl","sha256":"b"*64,"media_type":"application/jsonl"}}
        plan=compile_aliases(source)
        self.assertEqual(plan,compile_aliases(dict(reversed(list(source.items())))))
        self.assertEqual(plan["a"]["wire_name"],"batch-000001.jsonl")
        self.assertNotEqual(plan["a"]["wire_name"],plan["z"]["wire_name"])

    def test_missing_and_wrong_digest(self):
        p=json.loads((DEMO/"alias-plan.json").read_bytes())
        o=json.loads((DEMO/"alias-observed.json").read_bytes())
        o["row-01"]["sha256"]="0"*64
        del o["row-02"]
        r=review(p,o)
        self.assertEqual(r["unavailable"],["row-02"])
        self.assertEqual(r["mismatch"],{"row-01":["sha256"]})
        self.assertFalse(r["matched"])

    def test_pinned_example(self):
        raw=(DEMO/"alias-plan.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),"c3a1157c3959647bd6a144095461e7ebf318fe17f458c85f1e0887e956b4ea20")
        self.assertTrue(review(json.loads(raw),json.loads((DEMO/"alias-observed.json").read_bytes()))["matched"])
