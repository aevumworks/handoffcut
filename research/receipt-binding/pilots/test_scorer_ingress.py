import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from blind_receipts import Receipt, project, score_full_history
from score_blind_replay import probe, score_batch


class IngressTest(unittest.TestCase):
    def test_native_pairs_and_reversal(self):
        report = probe()
        self.assertEqual(report["physical_counts"], [1, 2, 1, 2])
        self.assertEqual(report["masked"], ["unknown"] * 4)
        self.assertEqual(report["retained"], ["yes", "no"] * 2)

    def test_semantics_beyond_the_matched_pair(self):
        for arm in (False, True):
            for rows, verdict in [
                ([], "no"), ([("target", "wanted")], "yes"),
                ([("target", "unknown")], "unknown"), ([("other", "wanted")], "no"),
                ([("target", "wanted"), ("target", "different")], "no"),
            ]:
                data = project([Receipt("a", str(i), *r) for i, r in enumerate(rows)],
                               retain_identity=arm)
                self.assertEqual(score_full_history(data), verdict)

    def test_reject_metadata_and_noncanonical_semantic_encodings(self):
        for data in (b'{"truth":1}', b'[["target","wanted","replay"]]',
                     b'[["target","wanted",true]]', b'[["target","wanted",8]]',
                     b'[["target","wanted",0,"id"]]', b'[["target","wanted"]]\n',
                     b'[["target","wanted"],["other","wanted"]]',
                     b'[["target","wanted",0],["target","different",0]]',
                     b'[["target","wanted",0],["target","wanted"]]',
                     b'[["target","wanted",0],["target","wanted",0],["target","wanted",1]]'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                score_full_history(data)

    def test_invalid_ingress_not_mistaken_for_unknown(self):
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            score_batch([b'{"scenario":"replay"}'])
        self.assertEqual(failure.exception.returncode, 2)
        self.assertEqual(failure.exception.stdout, b"")

    def test_no_case_label_in_invocation_or_staging(self):
        seen = []
        run = subprocess.run
        def inspect(argv, **kwargs):
            self.assertEqual(kwargs["env"], {})
            self.assertTrue(kwargs["close_fds"])
            self.assertEqual([p.name for p in Path(kwargs["cwd"]).iterdir()], ["score.py"])
            self.assertEqual(kwargs["input"], b'[["target","wanted"]]')
            seen.append((argv, kwargs["cwd"]))
            return run(argv, **kwargs)

        with patch.dict(os.environ, {"CASE_LABEL": "duplicate"}), patch(
                "score_blind_replay.subprocess.run", side_effect=inspect):
            data = [project([Receipt(label, label, "target", "wanted")], retain_identity=False)
                    for label in ("duplicate", "replay")]
            self.assertEqual(score_batch(data), ["yes", "yes"])
        self.assertEqual(seen[0], seen[1])

    def test_reject_a_verdict_for_other_bytes(self):
        wrong = subprocess.CompletedProcess([], 0, b"0" * 64 + b" no\n", b"")
        with patch("score_blind_replay.subprocess.run", return_value=wrong):
            with self.assertRaises(ValueError):
                score_batch([b"[]"])
