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

EXTRA_PINS={
 "gemini-lazy-import-decisions-cold.json":("924bfb3ca1b282c28b835cd5d5d49854667e63b0037bb0b480f8b40e7edac56e",[7,0,1,0]),
 "gemini-lazy-import-decisions-preaccess.json":("c303e15e26ee1e0f489eb53d80c4747b068bb4a5d00266aade4b850bfda78b23",[3,0,1,0]),
 "gemini-lazy-import-interactions-cold.json":("d3bad7d8568c2137092dca6005e58632865610827f740ff04296eb08d24eb5c9",[6,0,2,0]),
 "gemini-lazy-import-interactions-preaccess.json":("ceb2133768361258842e3e288fc6a2cc48fb1cb6519ebbe3b6465c9fcd2c2403",[2,0,2,0]),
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
    def test_other_resources_and_first_error(self):
        for name,(pin,misses) in EXTRA_PINS.items():
            raw=(ROOT/name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),pin)
            data=json.loads(raw)
            stages=review(data["observations"],data["resource"])
            self.assertEqual(stages,data["stages"])
            self.assertEqual([s["on_loop_cache_misses"] for s in stages],misses)
            with self.assertRaises(ValueError):
                review(data["observations"],"voices")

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
