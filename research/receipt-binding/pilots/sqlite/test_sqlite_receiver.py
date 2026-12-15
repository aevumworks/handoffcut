import sqlite3
import unittest
from contextlib import closing

from sqlite_receiver import DDL, GOOD, classify, observe, run, truth


class TestReceiver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = run()

    def test_projection(self):
        for name in ("replayed-log", "duplicate-v2", "superseded-v1"):
            self.assertEqual(self.rows["single"]["latest"], self.rows[name]["latest"])
        self.assertEqual(self.rows["replayed-log"]["history_rows"], 2)
        self.assertEqual(self.rows["replayed-log"]["oracle"], ("yes", "yes"))
        self.assertEqual(self.rows["duplicate-v2"]["oracle"], ("no", "yes"))
        self.assertEqual(self.rows["superseded-v1"]["latest_decision"], ("unknown", "yes"))

    def test_boundaries_and_namespace(self):
        for t in (29, 30, 31):
            row = self.rows[f"parent-{t}"]
            self.assertEqual(row["effects"], 1 if t == 31 else 2)
            self.assertEqual(row["thread_only"], ("unknown", "yes"))

    def test_incomplete(self):
        self.assertEqual(self.rows["empty"]["latest_decision"], ("unknown", "unknown"))
        self.assertEqual(self.rows["wrong-latest"]["oracle"], ("no", "yes"))
        self.assertEqual(self.rows["wrong-latest"]["latest_decision"], ("no", "unknown"))

    def test_invalid(self):
        for bad in [("thread", "42", "v1", 23), ("thread", None, "v2", 23)]:
            self.assertEqual(classify(([GOOD, bad], True)), ("unknown", "unknown"))

    def test_immutable_and_rollback(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(DDL)
            db.execute("INSERT INTO inbox VALUES(?,?,?,?)", GOOD)
            db.rollback()
            self.assertEqual(db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0], 0)
            db.execute("INSERT INTO inbox VALUES(?,?,?,?)", GOOD)
            for sql in ["UPDATE inbox SET version='v1'", "DELETE FROM inbox",
                        "INSERT INTO inbox SELECT * FROM inbox"]:
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql)


    def test_mutating_export_does_not_change_committed_truth(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(DDL)
            with db:
                db.executemany("INSERT INTO inbox VALUES(?,?,?,?)",
                               [("thread", "41", "v2", 11), GOOD])
            actual = truth(db)
            with db:
                db.execute("DELETE FROM receipts WHERE effect_id='41'")
            self.assertEqual(truth(db), actual)
            remaining, _ = observe(db)
            self.assertEqual(classify((remaining, False)), ("unknown", "yes"))

    def test_mask_before_dedup_does_not_leak_label(self):
        replay = [GOOD, GOOD]
        duplicate = [("thread", "41", "v2", 11), GOOD]
        # Timestamps are not part of the blinded scorer view. Masking identity
        # before reducing rows leaves these two sorted multisets identical.
        blinded = lambda rows: sorted((authority, version)
                                      for authority, _, version, _ in rows)
        self.assertEqual(blinded(replay), blinded(duplicate))
        self.assertNotEqual(classify((replay, True)), classify((duplicate, True)))

    def test_replayed_older_receipt_does_not_reorder_same_tick_effects(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(DDL)
            older = ("thread", "41", "v1", 23)
            with db:
                db.executemany("INSERT INTO inbox VALUES(?,?,?,?)", [older, GOOD])
            before = observe(db, latest=True)
            with db:
                db.execute("""
                    INSERT INTO receipts(origin,authority,effect_id,version,tick)
                    SELECT origin,authority,effect_id,version,tick
                      FROM receipts WHERE effect_id='41'
                """)
            self.assertEqual(before, ([GOOD], False))
            self.assertEqual(observe(db, latest=True), before)
            self.assertEqual(classify(observe(db)), ("no", "yes"))
