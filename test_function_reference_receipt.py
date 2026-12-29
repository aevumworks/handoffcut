import hashlib
import json
from pathlib import Path
import unittest

from function_reference_receipt import review


def raw(v):
    return json.dumps(v,ensure_ascii=False,separators=(",",":")).encode()


class FunctionReferenceReceiptTests(unittest.TestCase):
    def setUp(self):
        self.approved={"remove":[{"type":"function","name":"lookup","namespace":"alpha"}]}
        self.pin=hashlib.sha256(raw(self.approved)).hexdigest()

    def verdict(self,observed):
        return review(raw(self.approved),observed,self.pin)

    def test_native_captured_stable_and_beta_cases(self):
        data=json.loads((Path(__file__).parent/"examples/openai-function-reference-observed.json").read_text())
        self.assertEqual(data["sdk"],"7.82.1")
        self.assertEqual(data["live_requests"],0)
        self.assertEqual(len(data["rows"]),26)
        self.assertEqual({r["endpoint"] for r in data["rows"]},{"stable","beta"})
        for row in data["rows"]:
            with self.subTest(row=row["case"],api=row["endpoint"]):
                approval=raw(row["approved"])
                self.assertEqual(hashlib.sha256(approval).hexdigest(),row["approvalSha256"])
                result=review(approval,raw(row["observed"]),row["approvalSha256"])
                self.assertEqual(result,{key:row[key] for key in result})
                self.assertEqual(result["matched"],row["case"] in {"exact","valid_unqualified","field_order_only"})
                self.assertFalse(result["dispatch_authorized"])

    def test_json_member_order_not_identity_order(self):
        observed=b'{"remove":[{"namespace":"alpha","name":"lookup","type":"function"}]}'
        self.assertTrue(self.verdict(observed)["matched"])
        missing=b'{"remove":[{"name":"lookup","type":"function"}]}'
        self.assertTrue(self.verdict(missing)["function_reference_shape"])
        self.assertFalse(self.verdict(missing)["matched"])

    def test_unavailable_approval_and_malformed_observation(self):
        for malformed in (
            b'{"remove":[{"type":"function","name":"lookup","n\\u0061me":"other"}]}',
            b'{"remove":[{"type":"function","name":"lookup","namespace":null}]}',
            b'{"remove":[{"type":"function","name":"\\ud800"}]}',
            b'{"remove":[{"type":"function","name":"lookup","extra":true}]}',
            b'{"definition":{}}',
        ):
            value=self.verdict(malformed)
            self.assertFalse(value["matched"])
            self.assertFalse(value["function_reference_shape"])
        with self.assertRaises(ValueError):review(raw(self.approved),raw(self.approved),"0"*64)
        dup={"remove":self.approved["remove"]*2}
        b=raw(dup)
        with self.assertRaises(ValueError):review(b,b,hashlib.sha256(b).hexdigest())
        self.assertEqual(self.verdict(b)["reason"],"duplicate_reference")
