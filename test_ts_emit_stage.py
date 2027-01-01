import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from ts_emit_parity_receipt import snapshot,review
from ts_emit_stage import stage

DEMO=Path(__file__).resolve().parent/"examples/ts-emit-parity"
PLAN=json.loads((DEMO/"approved.json").read_bytes())


class EmitStageTests(unittest.TestCase):
    def test_extra_is_not_delivered(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);source=d/"candidate";dest=d/"stage"
            shutil.copytree(DEMO/"clean",source)
            (source/"retired.js").write_bytes(b"// synthetic orphan\n")
            old=snapshot(source)
            result=stage(PLAN,source,dest)
            self.assertEqual(result["excluded_unapproved_js"],["retired.js"])
            self.assertTrue(review(PLAN,dest)["matched"])
            self.assertEqual(snapshot(source),old)
            self.assertFalse((dest/"retired.js").exists())

    def test_stale_rejected_before_creation(self):
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/"stage"
            with self.assertRaises(ValueError):stage(PLAN,DEMO/"incremental",dest)
            self.assertFalse(dest.exists())

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)
            (dest/"marker").write_bytes(b"keep")
            with self.assertRaises(FileExistsError):stage(PLAN,DEMO/"clean",dest)
            self.assertEqual((dest/"marker").read_bytes(),b"keep")

    def test_stage_inside_source_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            shutil.copytree(DEMO/"clean",root/"candidate")
            with self.assertRaises(ValueError):stage(PLAN,root/"candidate",root/"candidate"/"stage")
            self.assertFalse((root/"candidate"/"stage").exists())
