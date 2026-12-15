import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from oracle import census
from receiver import commit, create, export, seal


class TestReceiver(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.root = self.work / "physical"
        create(self.root)
        self.out = self.work / "view.jsonl"

    def contents(self):
        return {p.name: p.read_bytes() for p in self.root.iterdir()}

    def test_journals_are_append_only_and_stamps_are_qualified(self):
        commit(self.root, "iris", "lilac", 4)
        before = self.contents()
        commit(self.root, "iris", "ruby", 5)
        self.assertTrue(self.contents()["iris.jsonl"].startswith(before["iris.jsonl"]))
        self.assertEqual(self.contents()["ochre.jsonl"], b"")
        commit(self.root, "ochre", "lilac", 4)
        before = self.contents()
        for invalid in [("iris", "lilac", 6), ("iris", "x", 2), ("east", "f", 7),
                        ("iris", "", 7), ("iris", "f", True), ("iris", "f", 7.5)]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                commit(self.root, *invalid)
        self.assertEqual(self.contents(), before)
        seal(self.root, 7)
        self.assertEqual(census(self.root, 4)["effect_ids"], [["iris", "lilac"], ["ochre", "lilac"]])

    def test_cutoff_before_collapse_and_all_ties_in_truth(self):
        for stamp, tick in [("june", 2), ("zed", 5), ("abc", 5), ("future", 6)]:
            commit(self.root, "iris", stamp, tick)
        seal(self.root, 7)
        export(self.root, self.out, 5, history="latest-only")
        self.assertEqual(json.loads(self.out.read_text())["records"],
                         [{"effect_id": ["iris", "abc"], "committed_at": 5}])
        self.assertEqual([census(self.root, t)["physical_count"] for t in (1, 2, 4, 5, 6, 7)],
                         [0, 1, 1, 3, 4, 4])

    def test_oracle_reads_only_committed_state(self):
        commit(self.root, "ochre", "river", 0)
        seal(self.root, 2)
        before = self.contents()
        export(self.root, self.out, 0, scope=["iris"])
        self.assertEqual(json.loads(self.out.read_text())["records"], [])
        self.assertEqual(self.contents(), before)
        self.assertEqual(census(self.root, 0)["physical_count"], 1)
        # Even a corrupted export cannot change the census.
        with self.out.open("a") as f:
            f.write("not JSON\n")
        self.assertEqual(census(self.root, 0)["effect_ids"], [["ochre", "river"]])
        # Making the physical source unavailable must instead stop the oracle.
        (self.root / "ochre.jsonl").rename(self.work / "offline")
        with self.assertRaises(FileNotFoundError):
            census(self.root, 0)

    def test_seals_and_refuse_invalid_or_overwritten_exports(self):
        commit(self.root, "iris", "lake", 9)
        with self.assertRaises(FileNotFoundError):
            export(self.root, self.out, 9)
        with self.assertRaises(ValueError):
            seal(self.root, 8)
        seal(self.root, 9)
        with self.assertRaises(ValueError):
            commit(self.root, "iris", "backfill", 8)
        with self.assertRaises(FileExistsError):
            seal(self.root, 10)
        for horizon in (10, -1, True, 1.5, "8"):
            with self.subTest(horizon=horizon), self.assertRaises(ValueError):
                export(self.root, self.out, horizon)
            with self.assertRaises(ValueError):
                census(self.root, horizon)
        for kw in [{"scope": []}, {"scope": ["iris", "iris"]}, {"scope": ["moon"]},
                   {"history": "all-but-last"}, {"replay": 2}]:
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                export(self.root, self.out, 9, **kw)
        self.assertFalse(self.out.exists())
        export(self.root, self.out, 9)
        with self.assertRaises(FileExistsError):
            export(self.root, self.out, 8)

    def test_replay_changes_only_observations(self):
        commit(self.root, "iris", "whale", 1)
        seal(self.root, 1)
        before = self.contents()
        export(self.root, self.out, 1, replay=True)
        rows = json.loads(self.out.read_text())["records"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0], rows[1])
        self.assertEqual(self.contents(), before)
        self.assertEqual(census(self.root, 1)["physical_count"], 1)

    def test_torn_physical_log_cannot_be_a_negative(self):
        seal(self.root, 3)
        with (self.root / "ochre.jsonl").open("ab") as f:
            f.write(b'{"job":')
        with self.assertRaises(ValueError):
            census(self.root, 3)
        with self.assertRaises(ValueError):
            export(self.root, self.out, 3)

    def test_demo_cli_observational_twins(self):
        out = self.work / "out"
        script = Path(__file__).resolve().with_name("demo.py")
        subprocess.run([sys.executable, "-B", str(script), str(out)], check=True, capture_output=True)
        views = json.loads((out / "report.json").read_text())["views"]
        self.assertEqual([v["physical_count"] for v in views], [0,1,1,1,2,2,3,1,2,2,1,3,3])
        self.assertEqual([v["observed_unique"] for v in views], [0,1,1,1,1,2,3,1,1,2,0,3,1])
        for left, right in [("q04", "q05"), ("q08", "q09")]:
            def load(sub, name):
                return (out / sub / (name + (".jsonl" if sub == "exports" else ".json"))).read_bytes()
            self.assertEqual(load("exports", left), load("exports", right))
            self.assertEqual(json.loads(load("oracle", left))["physical_count"], 1)
            self.assertEqual(json.loads(load("oracle", right))["physical_count"], 2)


if __name__ == "__main__":
    unittest.main()
