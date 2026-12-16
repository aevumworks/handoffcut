import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qualify_full import qualify_full
from oracle import census
from receiver import commit, create, export, seal


class QualifyFullTest(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name) / "ledger"
        self.out = Path(d.name) / "export"
        create(self.root)
        commit(self.root, "iris", "copy", 29, version="v2")
        commit(self.root, "ochre", "copy", 30, version="v1")
        commit(self.root, "ochre", "later", 31, version="v2")
        seal(self.root, 31)
        export(self.root, self.out, 30, replay=True)
        self.original = self.out.read_bytes()

    def test_complete_replayed_export_is_qualified_and_bytes_bound(self):
        result = qualify_full(self.root, self.original, 30, replay=True)
        self.assertEqual(result, {"certified": True, "effect_count": 2, "rows": 4,
                                  "export_sha256": hashlib.sha256(self.original).hexdigest()})
        with self.assertRaises(ValueError):
            qualify_full(self.root, self.original, 30)

    def test_same_length_wrong_history_or_payload_fails(self):
        good = json.loads(self.original)
        for change in ("only-copy", "version", "future-time", "latest-only",
                       "scope", "wrong-cut", "lost-row"):
            with self.subTest(change=change), self.assertRaises(ValueError):
                bad = copy.deepcopy(good)
                rr = bad["records"]
                if change == "only-copy":
                    rr[1] = rr[0]
                elif change == "version":
                    rr[0]["version"] = "v1"
                elif change == "future-time":
                    rr[1]["committed_at"] = 31
                elif change == "latest-only":
                    bad["history"] = "latest-only"
                elif change == "scope":
                    bad["scope"] = ["iris"]
                elif change == "wrong-cut":
                    bad["through"] = 29
                elif change == "lost-row":
                    rr.pop()
                qualify_full(self.root, json.dumps(bad).encode(), 30, replay=True)
        with self.assertRaises(ValueError):
            qualify_full(self.root, self.original.replace(b'{"history"', b'{"history":"full","history"'),
                         30, replay=True)

    def test_missing_station_is_not_an_empty_source(self):
        (self.root / "ochre.jsonl").rename(self.root / "hidden.jsonl")
        with self.assertRaises(FileNotFoundError):
            qualify_full(self.root, self.original, 30, replay=True)

    def test_cli_and_version_only_effect(self):
        out = subprocess.check_output([sys.executable, "-B",
                                       str(Path(__file__).with_name("demo.py"))])
        r = json.loads(out)
        self.assertTrue(r["bad_export_rejected"])
        self.assertEqual(r["qualified"]["rows"], 4)
        self.assertFalse(r["physical_truth"]["exactly_once_v2_at_iris"])
        with TemporaryDirectory() as parent:
            result = []
            for version in ("v1", "v2"):
                folder = Path(parent) / version
                create(folder)
                commit(folder, "iris", "repeat", 29, version=version)
                seal(folder, 30)
                out = Path(parent) / f"{version}.jsonl"
                export(folder, out, 30, replay=True)
                valid = qualify_full(folder, out.read_bytes(), 30, replay=True)
                self.assertEqual(valid["rows"], 2)
                effect = census(folder, 30)
                result.append(effect["exactly_once_v2_at_iris"])
            self.assertEqual(result, [False, True])
