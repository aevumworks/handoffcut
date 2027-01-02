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

    def test_native_mutation_and_snapshot_controls(self):
        payload=bytes(range(256))*1024
        pin=hashlib.sha256(payload).hexdigest()
        changed=hashlib.sha256(bytes([231])*len(payload)).hexdigest()
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"approved";p.write_bytes(payload)
            for version in ("3761","3770"):
                r=json.loads((ROOT/("streaming-upload-mutation-"+version+"-observed.json")).read_bytes())
                rows=r["cases"]
                self.assertEqual(len(rows),8)
                self.assertEqual({(c["mode"],c["fault"],c["policy"]) for c in rows},
                    {(m,f,p) for m in ("sync","async") for f in ("write","rate") for p in ("live","snapshot")})
                for c in rows:
                    self.assertTrue(c["source_mutated"] and c["owned_handle_closed"])
                    self.assertEqual(len(c["attempts"]),2)
                    first,last=c["attempts"]
                    self.assertEqual(first["sha256"],hashlib.sha256(payload[:first["length"]]).hexdigest())
                    self.assertEqual(last["sha256"],pin if c["policy"]=="snapshot" else changed)
                    result=review(p,c["attempts"],pin)
                    self.assertEqual(result,c["receipt"])
                    self.assertEqual(result["accepted"],c["policy"]=="snapshot")
                    self.assertFalse(result["remote_effect_known"])
