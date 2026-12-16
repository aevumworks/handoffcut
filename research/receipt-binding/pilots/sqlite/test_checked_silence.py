import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from checked_silence import DECISION_LEDGER, assess
from silence import Contract
from sqlite_receiver import DDL, observe

ACTIVE = Contract("op47", 30, frozenset({"policy"}))
TRUSTED = "controller"
INTENT = "intentional_silence"
NOT_INTENT = "not_intentional_silence"


class TestDecisionLedger(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "fixture.db"
        self.writer = sqlite3.connect(self.file)
        self.addCleanup(self.writer.close)
        self.writer.executescript(DDL + DECISION_LEDGER)

    def control(self, state, reason="", at=30, job=ACTIVE.obligation, source=TRUSTED, rid="d1"):
        with self.writer:
            self.writer.execute("INSERT INTO decision_log VALUES (?,?,?,?,?,?)",
                                (job,source,state,reason,at,rid))

    def effect(self, at=30, where="thread"):
        with self.writer:
            self.writer.execute("INSERT INTO inbox VALUES (?,?,?,?)", (where,"e1","v2",at))

    def result(self, complete=True, scope=("thread","room"), contract=ACTIVE):
        return assess(self.file, contract, trusted_source=TRUSTED,
                      complete_decisions=complete, scope=scope)

    def test_identical_empty_receiver_export_hides_distinct_decision_outcomes(self):
        before = observe(self.writer)
        self.assertEqual(self.result()["silence"], NOT_INTENT)
        self.control("queued")
        self.assertEqual(self.result()["silence"], NOT_INTENT)
        self.control("suppress","policy",rid="d2")
        self.assertEqual(observe(self.writer), before)
        self.assertEqual(self.result()["silence"], INTENT)

    def test_send_intent_without_effect_does_not_prove_silence(self):
        self.control("send")
        self.assertEqual(self.result()["silence"], NOT_INTENT)

    def test_suppression_after_cut_or_another_operation_does_not_close(self):
        self.control("suppress","policy",at=31)
        self.control("suppress","policy",job="other",rid="d2")
        self.control("suppress","policy",source="not-controller",rid="d3")
        self.assertEqual(self.result()["silence"], NOT_INTENT)

    def test_exact_cut_evaluates_both_ledgers_and_late_effect_is_not_backdated(self):
        self.control("suppress","policy")
        self.effect(at=31)
        self.assertEqual(self.result()["silence"], INTENT)

    def test_known_effect_at_cut_refutes_silence(self):
        self.control("suppress","policy")
        self.effect(at=30)
        self.assertEqual(self.result()["silence"], NOT_INTENT)

    def test_missing_effect_or_decision_coverage_cannot_prove_silence(self):
        self.control("suppress","policy")
        self.assertEqual(self.result(scope=("thread",))["silence"], "unknown")
        self.assertEqual(self.result(complete=False)["silence"], "unknown")

    def test_policy_disallows_a_real_suppress_decision(self):
        self.control("suppress","policy")
        forbidden = Contract(ACTIVE.obligation, ACTIVE.cutoff, frozenset())
        self.assertEqual(self.result(contract=forbidden)["silence"], NOT_INTENT)

    def test_replay_does_not_conflict_but_new_terminal_does(self):
        self.control("suppress","policy")
        self.control("suppress","policy")
        self.assertEqual(self.result()["silence"], INTENT)
        self.control("send",rid="d2")
        self.assertEqual(self.result(), {"status":"invalid_evidence"})
