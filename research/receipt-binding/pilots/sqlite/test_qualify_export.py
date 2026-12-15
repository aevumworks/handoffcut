import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qualify_export import qualify
from sqlite_receiver import DDL, observe

A = ("thread", "42", "v2", 23)
B = ("thread", "43", "v2", 23)
AT_CUT = ("room", "42", "v1", 30)
LATE = ("room", "44", "v2", 31)


class TestSQLiteQualification(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "sink.db"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript(DDL)
        with self.db:
            self.db.executemany("INSERT INTO inbox VALUES (?,?,?,?)", (A, B, AT_CUT, LATE))

    def observe(self, *, scope=("thread", "room"), mode="full"):
        rows, _ = observe(self.db, latest=(mode=="latest-only"), scopes=scope)
        return dict(through=30, scope=sorted(scope), history=mode, rows=rows)

    def replay_a(self):
        with self.db:
            self.db.execute("""
                INSERT INTO receipts(origin,authority,effect_id,version,tick)
                SELECT origin,authority,effect_id,version,tick FROM receipts
                WHERE authority='thread' AND effect_id='42' LIMIT 1
            """)

    def test_same_local_id_different_authority_and_inclusive_cut(self):
        self.assertEqual(qualify(self.path, self.observe(), cutoff=30), {
            "covers_full_history":True, "checked_rows":3, "checked_distinct":3})

    def test_replay_requires_explicit_multiplicity_but_not_export_order(self):
        self.replay_a()
        view = self.observe()
        view["rows"].reverse()
        self.assertEqual(qualify(self.path, view, cutoff=30, replayed=[A[:2]])["checked_rows"], 4)
        for expected in ([], [A[:2], A[:2]]):
            with self.assertRaisesRegex(ValueError, "independently reconstructed"):
                qualify(self.path, view, cutoff=30, replayed=expected)

    def test_same_count_does_not_excuse_replaced_effect(self):
        with self.db:
            self.db.execute("DELETE FROM receipts WHERE effect_id='43'")
        self.replay_a()
        view = self.observe()
        self.assertEqual(len(view["rows"]), 3)
        with self.assertRaisesRegex(ValueError, "independently reconstructed"):
            qualify(self.path, view, cutoff=30)

    def test_late_or_wrong_version_receipt_cannot_certify(self):
        for invalid in (LATE, ("room", "42", "v2", 30)):
            with self.subTest(invalid=invalid):
                view = self.observe()
                view["rows"][-1] = invalid
                with self.assertRaisesRegex(ValueError, "independently reconstructed"):
                    qualify(self.path, view, cutoff=30)

    def test_scoped_or_latest_observation_is_not_complete(self):
        for scope, mode in ((("thread",), "full"), (("thread","room"), "latest-only")):
            view = self.observe(scope=scope, mode=mode)
            self.assertFalse(qualify(self.path, view, cutoff=30, scope=scope, mode=mode)["covers_full_history"])
            with self.assertRaisesRegex(ValueError, "envelope"):
                qualify(self.path, view, cutoff=30)

    def test_same_tick_old_replayed_row_does_not_become_latest(self):
        self.replay_a()
        view = self.observe(mode="latest-only")
        self.assertIn(B, view["rows"])
        self.assertFalse(qualify(self.path, view, cutoff=30, mode="latest-only")["covers_full_history"])
        view["rows"] = [A, AT_CUT]
        with self.assertRaisesRegex(ValueError, "independently reconstructed"):
            qualify(self.path, view, cutoff=30, mode="latest-only")

    def test_wrong_tick_type_is_invalid(self):
        view = self.observe()
        view["through"] = True
        with self.assertRaisesRegex(ValueError, "envelope"):
            qualify(self.path, view, cutoff=30)


    def test_missing_physical_sink_is_not_empty_truth(self):
        path = self.path.with_name("misplaced.db")
        with self.assertRaises(sqlite3.OperationalError):
            qualify(path, self.observe(), cutoff=30)
        self.assertFalse(path.exists())
