import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import checked_decision
from checked_decision import assess
from sqlite_receiver import DDL, classify, observe, truth

GOOD = ("thread", "42", "v2", 23)
EXTRA = ("thread", "41", "v2", 11)


class TestCheckedDecision(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "closed.db"
        self.writer = sqlite3.connect(self.path)
        self.addCleanup(self.writer.close)
        self.writer.execute("PRAGMA journal_mode = WAL")
        self.writer.executescript(DDL)
        with self.writer:
            self.writer.execute("INSERT INTO inbox VALUES(?,?,?,?)", GOOD)

    def extra(self):
        with self.writer:
            self.writer.execute("INSERT INTO inbox VALUES(?,?,?,?)", EXTRA)

    def test_intact_and_latest_controls(self):
        full = assess(self.path)
        self.assertEqual(full, {"status":"ok", "exactly_once":"yes",
                                "at_least_once":"yes", "covers_full_history":True})
        self.assertEqual(assess(self.path, latest=True),
                         dict(full, exactly_once="unknown", covers_full_history=False))
        self.extra()
        self.assertEqual(assess(self.path)["exactly_once"], "no")

    def test_real_observer_loses_one_of_two_records_and_gate_blocks(self):
        self.extra()
        with self.writer:
            self.writer.execute("DELETE FROM receipts WHERE effect_id='41'")
        self.assertEqual(truth(self.writer)[0], 2)
        self.assertEqual(classify(observe(self.writer)), ("yes", "yes"))
        with patch.object(checked_decision, "classify") as uncalled:
            self.assertEqual(assess(self.path), {"status":"invalid_evidence"})
            uncalled.assert_not_called()

    def test_concurrent_commit_after_observation_cannot_change_its_snapshot(self):
        def observe_and_write(*args, **kwargs):
            captured = observe(*args, **kwargs)
            self.extra()
            return captured

        with patch.object(checked_decision, "observe", side_effect=observe_and_write):
            self.assertEqual(assess(self.path)["exactly_once"], "yes")
        self.assertEqual(truth(self.writer)[0], 2)
        self.assertEqual(assess(self.path)["exactly_once"], "no")

    def test_storage_failure_is_not_uncertain_delivery(self):
        self.assertEqual(assess(self.path.with_name("missing.db")), {"status":"error"})

    def test_replacing_missing_receipt_with_replay_preserves_count_not_proof(self):
        self.extra()
        with self.writer:
            self.writer.execute("DELETE FROM receipts WHERE effect_id='41'")
            self.writer.execute("""
                INSERT INTO receipts(origin,authority,effect_id,version,tick)
                SELECT origin,authority,effect_id,version,tick FROM receipts
                WHERE effect_id='42'
            """)
        self.assertEqual(len(observe(self.writer)[0]), truth(self.writer)[0])
        with patch.object(checked_decision, "classify") as uncalled:
            self.assertEqual(assess(self.path), {"status":"invalid_evidence"})
            uncalled.assert_not_called()
