"""Black-box tests for the independent JSONL fixture. No external services."""

import json
import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from decision_audit import decide, write_log


ROW = dict(obligation="notice", source="queue", state="suppress",
           reason="unchanged", tick=7, receipt_id="r1")
YES = {"status": "ok", "silence": "intentional_silence"}
NO = {"status": "ok", "silence": "not_intentional_silence"}
UNKNOWN = {"status": "ok", "silence": "unknown"}
INVALID = {"status": "invalid_evidence"}


class DecisionAuditTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "audit.jsonl"

    def read(self, **overrides):
        args = dict(obligation="notice", cutoff=7, source="queue",
                    authorized_reasons={"unchanged"}, effects_lower_bound=0,
                    effects_complete=True, log_complete=True)
        return decide(self.path, **(args | overrides))

    def test_requires_both_complete_and_zero_effects(self):
        write_log(self.path, [ROW])
        for log, effects, count in product((False, True), (False, True), (0, 1)):
            with self.subTest(log=log, effects=effects, count=count):
                expected = NO if count else YES if log and effects else UNKNOWN
                self.assertEqual(self.read(log_complete=log, effects_complete=effects,
                                           effects_lower_bound=count), expected)

    def test_no_decision_and_forbidden_silence(self):
        write_log(self.path, [])
        self.assertEqual(self.read(effects_complete=False), NO)
        self.assertEqual(self.read(log_complete=False), UNKNOWN)
        self.assertEqual(self.read(log_complete=False, authorized_reasons=[]), NO)
        self.assertEqual(self.read(log_complete=False, effects_lower_bound=2), NO)

    def test_only_queued_is_not_a_terminal(self):
        queued = dict(ROW, state="queued", reason="")
        write_log(self.path, [queued, queued, dict(queued, receipt_id="r2")])
        self.assertEqual(self.read(), NO)
        self.assertEqual(self.read(log_complete=False), UNKNOWN)

    def test_send_is_definitive_even_with_incomplete_evidence(self):
        write_log(self.path, [dict(ROW, state="send")])
        self.assertEqual(self.read(effects_complete=False, log_complete=False), NO)

    def test_suppression_requires_exact_reason(self):
        write_log(self.path, [ROW])
        self.assertEqual(self.read(authorized_reasons=("changed",), log_complete=False), NO)
        self.assertEqual(self.read(authorized_reasons=frozenset()), NO)

    def test_scope_inclusive_cutoff_and_identical_replay(self):
        send = dict(ROW, state="send")
        write_log(self.path, [dict(send, tick=8), ROW, dict(send, obligation="other"),
                              dict(send, source="other"), ROW,
                              dict(ROW, receipt_id="q", tick=4, state="queued")])
        self.assertEqual(self.read(), YES)
        self.assertEqual(self.read(cutoff=6), NO)
        self.assertEqual(self.read(cutoff=8), INVALID)

    def test_receipt_reuse_with_changed_data_invalid(self):
        write_log(self.path, [dict(ROW, state="queued"), ROW])
        self.assertEqual(self.read(), INVALID)

    def test_distinct_terminal_ids_even_if_identical_verdict_invalid(self):
        write_log(self.path, [ROW, dict(ROW, receipt_id="r2")])
        self.assertEqual(self.read(), INVALID)

    def test_conflicting_terminal_states_not_masked_by_an_effect(self):
        write_log(self.path, [ROW, dict(ROW, state="send", receipt_id="r2")])
        self.assertEqual(self.read(effects_lower_bound=1), INVALID)

    def test_malformed_lines_invalidate_the_entire_file(self):
        good = json.dumps(ROW).encode()
        for line in (good, b'{"tick":', b"\n", b"\xff\n", b"[]\n",
                     b'{"tick":7,' + good[1:] + b"\n",
                     good.replace(b'"r1"', b'"\\ud800"') + b"\n"):
            with self.subTest(line=line):
                self.path.write_bytes(good + b"\n" + line)
                self.assertEqual(self.read(), INVALID)

    def test_bad_rows_rejected_on_both_write_and_read(self):
        for changes in ({"tick": True}, {"tick": 7.0}, {"reason": None},
                        {"state": "defer"}, {"receipt_id": ""}, {"extra": 1}):
            with self.subTest(changes=changes):
                bad = ROW | changes
                with self.assertRaises(ValueError):
                    write_log(self.path, [ROW, bad])
                self.assertFalse(self.path.exists())
                self.path.write_text(json.dumps(bad) + "\n", encoding="utf-8")
                self.assertEqual(self.read(), INVALID)
                self.path.unlink()

    def test_bad_query_not_coerced(self):
        write_log(self.path, [ROW])
        for args in ({"cutoff": True}, {"source": None}, {"obligation": ""},
                     {"authorized_reasons": "unchanged"}, {"effects_lower_bound": -1},
                     {"effects_complete": 1}, {"log_complete": "false"}):
            with self.subTest(args=args):
                self.assertEqual(self.read(**args), INVALID)

    def test_io_failure_is_not_an_empty_log(self):
        self.assertEqual(self.read(), {"status": "error"})

    def test_exclusive_create_and_utf8_roundtrip(self):
        reason = "未变化\n继续"
        write_log(self.path, [dict(ROW, reason=reason)])
        with self.assertRaises(FileExistsError):
            write_log(self.path, [])
        self.assertEqual(self.read(authorized_reasons=[reason]), YES)


if __name__ == "__main__":
    unittest.main()
