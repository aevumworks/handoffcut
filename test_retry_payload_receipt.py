import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from retry_payload_receipt import review

ROOT=Path(__file__).resolve().parent
class RetryPayload(unittest.TestCase):
    def test_native_records_and_controls(self):
        payload=bytes(range(256))*1024
        pin=hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"data";p.write_bytes(payload)
            for filename in ("streaming-upload-retry-observed.json","streaming-upload-retry-3761-observed.json"):
                rows=json.loads((ROOT/filename).read_bytes())["cases"]
                self.assertEqual(len(rows),4)
                for c in rows:
                    r=review(p,c["attempts"],pin)
                    self.assertTrue(r["accepted"]);self.assertFalse(r["remote_effect_known"])
                    self.assertEqual(r["complete_transmissions"],1 if c["fault"]=="write" else 2)
                    altered=copy.deepcopy(c["attempts"]);altered[-1]["sha256"]="0"*64
                    self.assertFalse(review(p,altered,pin)["accepted"])
                    altered=copy.deepcopy(c["attempts"]);altered[-1]["complete"]=False
                    self.assertFalse(review(p,altered,pin)["accepted"])
            with self.assertRaises(ValueError):review(p,rows[0]["attempts"],"0"*64)
