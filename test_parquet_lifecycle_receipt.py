import hashlib,json,unittest
from pathlib import Path
from parquet_lifecycle_receipt import review

ROOT=Path(__file__).resolve().parent
PINS={
 "parquet-lifecycle-223-observed.json":"bc3b2e92a6984da0f4d4287f24dc0bb711ecc4d5b0d483317dfb1a48ba43468f",
 "parquet-lifecycle-312-observed.json":"9d154271f9babf91fc3091d5353553904bde3cab3553e8f5ece53dda12f19e98",
}

class LifecycleTests(unittest.TestCase):
    def report(self):
        return json.loads((ROOT/"parquet-lifecycle-312-observed.json").read_bytes())
    def test_native_pinned_matrix(self):
        for file,pin in PINS.items():
            raw=(ROOT/file).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),pin)
            r=review(json.loads(raw))
            self.assertFalse(r["all_modes_passed"])
            self.assertTrue(r["same_process_pair_differs_from_isolated"])
            self.assertEqual(r["modes"]["pytester_pair"]["statuses"],["passed","duplicate_extension"])
            self.assertTrue(r["modes"]["pytester_prewarmed_pair"]["passed"])
    def test_missing_case_rejected(self):
        r=self.report();r["rows"][0]["cases"].pop()
        with self.assertRaises(ValueError):review(r)
    def test_green_exit_is_not_enough(self):
        r=self.report();r["rows"][1]["exit"]=0
        self.assertFalse(review(r)["modes"]["pytester_pair"]["passed"])
        r["rows"][1]["cases"][1]["status"]="passed"
        self.assertTrue(review(r)["all_modes_passed"])
