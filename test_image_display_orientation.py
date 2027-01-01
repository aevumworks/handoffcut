import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parent
class OrientationCaptureTests(unittest.TestCase):
    def test_actual_sdk_captures(self):
        for tag in ("311","312"):
            x=json.loads((ROOT/f"image-orientation-{tag}-observed.json").read_bytes())
            rows=x["cases"];self.assertEqual(len(rows),48)
            self.assertEqual(sum(not r["display_matches"] for r in rows),29)
            self.assertTrue(all(r["orientation"]==1 for r in rows))
            self.assertTrue(all(r["display_matches"] and r["normalized_matches"] for r in rows if r["mode"]=="explicit-normalized-png"))
            self.assertEqual(sum(not r["display_matches"] for r in rows if r["mode"]=="explicit-raw-png"),14)
