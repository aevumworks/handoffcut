import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from embedding_batch_source_receipt import SCHEMA, review

ROUTE = "/v1/models/fixture:asyncBatchEmbedContent"


def contract(config):
    return {"schema": SCHEMA, "method": "POST", "path": ROUTE, "input_config": config}


def capture(config):
    return {"method": "POST", "path": ROUTE, "body": {"batch": {"inputConfig": config}}}


def row(text):
    return {"request": {"content": {"role": "user", "parts": [{"text": text}]},
                        "outputDimensionality": 8}}


def inline(*texts):
    return {"requests": {"requests": [row(t) for t in texts]}}


class BatchTests(unittest.TestCase):
    def test_file_identity_and_route(self):
        a = contract({"file_name": "files/approved"})
        self.assertTrue(review(a, capture(a["input_config"]))["matches"])
        for b in ({"file_name": "files/other"}, {"file_name": ""}, {"file_name": "files/approved", **inline("x")}):
            self.assertFalse(review(a, capture(b))["matches"])
        b = capture(a["input_config"]); b["path"] = ROUTE.replace("fixture", "other")
        self.assertFalse(review(a, b)["route_matches"])

    def test_inline_order_and_repetitions(self):
        a = contract(inline("a", "a", "b"))
        self.assertTrue(review(a, capture(inline("a", "a", "b")))["matches"])
        for rows in (inline("a", "b"), inline("b", "a", "a"), inline("a", "b", "a")):
            self.assertFalse(review(a, capture(rows))["matches"])
        b = inline("a", "a", "b")
        b["requests"]["requests"][1]["request"]["outputDimensionality"] = 8.0
        self.assertFalse(review(a, capture(b))["matches"])

    def test_collapse_and_empty_source(self):
        a = contract(inline("a", "b"))
        collapsed = inline("a")
        collapsed["requests"]["requests"][0]["request"]["content"]["parts"].append({"text": "b"})
        r = review(a, capture(collapsed))
        self.assertEqual(r["observed_inline_rows"], 1)
        self.assertFalse(r["matches"])
        self.assertFalse(review(a, capture(inline()))["observed_source_supported"])

    def test_invalid_approved_and_missing_evidence(self):
        for bad in ({"file_name": ""}, inline(), {"file_name": "files/x", **inline("x")}):
            with self.assertRaises(ValueError):
                review(contract(bad), capture(bad))
        a = contract(inline("x"))
        with self.assertRaises(ValueError):
            review(a, {"method": "POST", "path": ROUTE, "body": {}})

    def test_exact_selected_encoding_and_late_malformed_value(self):
        from embedding_batch_source_receipt import _compare_selected,encoded
        a=inline(*(["甲🦤\n", 'quoted " ', "é"]*120))
        variants=[copy.deepcopy(a),inline("short"),copy.deepcopy(a),copy.deepcopy(a)]
        variants[2]["requests"]["requests"][-1]["request"]["content"]["parts"][0]["text"]="late"
        variants[3]["requests"]["requests"][0]["request"]["outputDimensionality"]=8.0
        for b in variants:
            x,y=encoded(a),encoded(b)
            self.assertEqual(_compare_selected(a,b),(x==y,hashlib.sha256(x).hexdigest(),hashlib.sha256(y).hexdigest()))
        # A tuple is unsupported as a captured roster but has the same
        # JSON serialization as a list. Different encoder chunk boundaries
        # still preserve the old byte-comparison diagnostic, not admission.
        b=copy.deepcopy(a)
        b["requests"]["requests"]=tuple(b["requests"]["requests"])
        self.assertEqual(encoded(a),encoded(b))
        result=review(contract(a),capture(b))
        self.assertTrue(result["selected_source_matches"])
        self.assertFalse(result["observed_source_supported"])
        self.assertFalse(result["matches"])
        # A mismatch at the start cannot mask a malformed final value.
        b=copy.deepcopy(variants[2])
        b["requests"]["requests"][0]["request"]["title"]="different"
        b["requests"]["requests"][-1]["request"]["outputDimensionality"]=float("nan")
        with self.assertRaises(ValueError):_compare_selected(a,b)

    def test_cli_pin_and_duplicate(self):
        a = contract(inline("x", "y"))
        with tempfile.TemporaryDirectory() as d:
            approved, received = [Path(d) / n for n in ("approved.json", "received.json")]
            raw = json.dumps(a).encode()
            approved.write_bytes(raw)
            pin = hashlib.sha256(raw).hexdigest()
            cmd = [sys.executable, "-S", "-B", str(Path(__file__).with_name("embedding_batch_source_receipt.py")),
                   str(approved), str(received), "--require-approved-sha256"]
            for c, wanted in ((capture(inline("x", "y")), 0), (capture(inline("y", "x")), 1)):
                received.write_bytes(json.dumps(c).encode())
                p = subprocess.run(cmd + [pin], capture_output=True)
                self.assertEqual(p.returncode, wanted)
            self.assertEqual(subprocess.run(cmd + ["0"*64], capture_output=True).returncode, 2)
            received.write_bytes(b'{"method":"POST","method":"GET"}')
            self.assertEqual(subprocess.run(cmd + [pin], capture_output=True).returncode, 2)
            self.assertEqual(approved.read_bytes(), raw)


if __name__ == "__main__":
    unittest.main()
