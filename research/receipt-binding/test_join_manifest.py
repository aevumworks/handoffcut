from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from join_manifest import assemble, make_seal, score_sealed, strict_json


MANIFEST = [dict(receiver=s, id=i) for s, i in product(("sqlite", "file"), ("a", "b"))]


class ManifestTest(unittest.TestCase):
    def test_all_panel_availability_patterns_separately(self):
        for p in range(16):
            pred = [dict(r, prediction="unknown") for i, r in enumerate(MANIFEST)
                    if p >> i & 1]
            for t in range(16):
                truth = [dict(r, truth="unknown") for i, r in enumerate(MANIFEST)
                         if t >> i & 1]
                for c in range(16):
                    cert = [dict(r, certified=False) for i, r in enumerate(MANIFEST)
                            if c >> i & 1]
                    out = assemble(list(reversed(MANIFEST)), pred, truth, cert)
                    for receiver, v in out["coverage"].items():
                        num = lambda table: sum(r["receiver"] == receiver for r in table)
                        self.assertEqual(v["scheduled"], 2)
                        self.assertEqual(v["missing_prediction"], 2-num(pred))
                        self.assertEqual(v["explicit_abstentions"], num(pred))
                        self.assertEqual(v["missing_truth"], 2-num(truth))
                        self.assertEqual(v["explicit_unknown_truth"], num(truth))
                        self.assertEqual(v["missing_certification"], 2-num(cert))
                        self.assertEqual(v["explicit_uncertified"], num(cert))
                        self.assertEqual(out["scores"][receiver]["rows"], 2)

    def test_partial_tables_do_not_turn_into_success_or_certification(self):
        r = MANIFEST[0]
        got = assemble(MANIFEST, [dict(r, prediction="delivered")],
                       [dict(r, truth="delivered")], [])
        self.assertEqual(got["scores"]["sqlite"]["known_positive_confirmations"], 1)
        self.assertEqual(got["scores"]["sqlite"]["known_certified_positives"], 0)
        self.assertEqual(got["coverage"]["sqlite"]["missing_certification"], 2)

    def test_invalid_or_outside_cohort(self):
        r = dict(MANIFEST[0], prediction="delivered")
        bad = [(MANIFEST + MANIFEST, [], [], []),
               (MANIFEST, [r, r], [], []),
               (MANIFEST, [dict(r, receiver="third")], [], []),
               (MANIFEST, [], [], [dict(MANIFEST[0], certified="false")])]
        for args in bad:
            with self.assertRaises(ValueError):
                assemble(*args)

    def test_exact_bytes_bind_the_prediction_table(self):
        asbytes = lambda v: json.dumps(v).encode("utf-8")
        m = asbytes(MANIFEST)
        p = asbytes([dict(MANIFEST[0], prediction="delivered")])
        t = asbytes([dict(MANIFEST[0], truth="delivered")])
        c = asbytes([dict(MANIFEST[0], certified=True)])
        seal = make_seal(m, p)
        self.assertEqual(score_sealed(seal, m, p, t, c)["scores"]["sqlite"]
                         ["certified_positive_confirmations"], 1)
        for m2, p2 in ((m + b" ", p), (m, p + b" "), (m, b"invalid JSON")):
            with self.assertRaisesRegex(ValueError, "do not match"):
                score_sealed(seal, m2, p2, b"invalid truth", c)
        with self.assertRaisesRegex(ValueError, "repeated JSON key"):
            strict_json(b'{"truth":"unknown","truth":"delivered"}')

    def test_cli_does_not_need_truth_to_seal_and_mismatch_stops_before_truth(self):
        script = Path(__file__).with_name("join_manifest.py")
        with TemporaryDirectory() as d:
            m, p, t, c, seal = (Path(d) / name for name in "m p t c seal".split())
            m.write_text(json.dumps(MANIFEST), encoding="utf-8")
            p.write_text("[]", encoding="utf-8")
            base = [sys.executable, str(script)]
            seal.write_bytes(subprocess.check_output(base + ["seal", str(m), str(p)]))
            p.write_text("[] ", encoding="utf-8")
            score = base + ["score", str(m), str(p), str(t), str(c), "--seal", str(seal)]
            bad = subprocess.run(score, capture_output=True)
            self.assertEqual(bad.returncode, 2)
            self.assertIn(b"do not match", bad.stderr)
            self.assertNotIn(b"No such file", bad.stderr)
            p.write_text("[]", encoding="utf-8")
            for path in (t, c):
                path.write_text("[]", encoding="utf-8")
            got = json.loads(subprocess.check_output(score))
            self.assertEqual(got["coverage"]["file"]["scheduled"], 2)
            self.assertEqual(got["coverage"]["file"]["missing_truth"], 2)

    def test_independent_certificate_flip_is_rejected_before_truth(self):
        script = Path(__file__).with_name("join_manifest.py")
        with TemporaryDirectory() as d:
            m, p, t, c, seal, certseal = (Path(d) / name for name in
                                         "m p t c seal certseal".split())
            m.write_text(json.dumps(MANIFEST), encoding="utf-8")
            p.write_text("[]", encoding="utf-8")
            c.write_text(json.dumps([dict(MANIFEST[0], certified=True)]),
                         encoding="utf-8")
            base = [sys.executable, str(script)]
            certseal.write_bytes(subprocess.check_output(
                base + ["seal-certifications", str(m), str(c)]))
            seal.write_bytes(subprocess.check_output(base + ["seal", str(m), str(p)]))
            args = base + ["score", str(m), str(p), str(t), str(c), "--seal",
                           str(seal), "--certification-seal", str(certseal)]
            old = c.read_bytes()
            c.write_bytes(old.replace(b"true", b"false"))
            bad = subprocess.run(args, capture_output=True)
            self.assertEqual(bad.returncode, 2)
            self.assertIn(b"certifications do not match", bad.stderr)
            self.assertNotIn(b"No such file", bad.stderr)
            c.write_bytes(old)
            t.write_text("[]", encoding="utf-8")
            parsed = json.loads(subprocess.check_output(args))
            self.assertTrue(parsed["certification_bytes_match_saved_seal"])
            self.assertEqual(parsed["scores"]["sqlite"]["certified_rows"], 1)
            parsed = json.loads(subprocess.check_output(args[:-2]))
            self.assertFalse(parsed["certification_bytes_match_saved_seal"])
