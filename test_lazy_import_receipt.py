import hashlib
import json
from pathlib import Path
import unittest
from lazy_import_receipt import review

ROOT=Path(__file__).resolve().parent
PINS={
 "gemini-lazy-import-cold.json":"5c6207950ee3b21e5d0b22072a3e710d2a5f2d5cdde27d629439b96bf968ebf9",
 "gemini-lazy-import-preaccess.json":"941d864ba3a806109f799759a38654401cc9d7787543cb98819f4a7a293bd32d",
}

class LazyImportReceiptTests(unittest.TestCase):
    def test_pinned_observations(self):
        for name,pin in PINS.items():
            raw=(ROOT/name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),pin)
            data=json.loads(raw)
            stages=review(data["observations"])
            self.assertEqual(stages,data["stages"])
            self.assertEqual([s["on_loop_cache_misses"] for s in stages],
                             [2 if data["preaccess"] else 6,0,1,0])
            self.assertTrue(all(s["on_loop_lookups"]>0 for s in stages))
    def test_missing_or_wrong_request(self):
        rows=json.loads((ROOT/"gemini-lazy-import-cold.json").read_bytes())["observations"]
        with self.assertRaises(ValueError):
            review(rows[:-1])
        rows[0]["requests"]=[]
        with self.assertRaises(ValueError):
            review(rows)
    def test_cache_hit_is_not_cache_miss(self):
        rows=json.loads((ROOT/"gemini-lazy-import-cold.json").read_bytes())["observations"]
        rows[0]["lookups"]=[["google.genai._gaos.models.fake",False,True],
                             ["google.genai._gaos.models.fake",True,False]]
        got=review(rows)[0]
        self.assertEqual(got["on_loop_lookups"],1)
        self.assertEqual(got["on_loop_cache_misses"],0)
