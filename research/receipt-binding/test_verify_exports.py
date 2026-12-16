"""Start from physically generated JSONL data, then check preserved bytes."""
import json
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "jsonl-dev"))
from oracle import census
from qualify_full import qualify_full
from receiver import commit, create, export, seal
from join_manifest import make_certification_seal, require_certification_match, strict_json
from verify_exports import verify_certified_exports


class ExportBindingTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        self.raw, self.certification = [], []
        for receiver, version in (("r1", "v2"), ("r2", "v1")):
            ledger = folder / receiver
            create(ledger)
            commit(ledger, "iris", "same", 1, version=version)
            seal(ledger, 2)
            path = folder / f"{receiver}.json"
            export(ledger, path, 1, replay=True)
            body = path.read_bytes()
            result = qualify_full(ledger, body, 1, replay=True)
            self.assertEqual(census(ledger, 1)["exactly_once_v2_at_iris"], version == "v2")
            self.raw.append((receiver, "shared", body))
            self.certification.append(dict(receiver=receiver, id="shared", certified=True,
                                           export_sha256=result["export_sha256"]))
        self.manifest = b'[{"receiver":"r1","id":"shared"},{"receiver":"r2","id":"shared"}]'
        self.cert_bytes = json.dumps(self.certification).encode("utf-8")
        self.commitment = make_certification_seal(self.manifest, self.cert_bytes)

    def verify(self, raw, cert=None):
        if cert is None:
            cert = self.cert_bytes
        require_certification_match(self.commitment, self.manifest, cert)
        return verify_certified_exports(strict_json(cert), raw)

    def test_exact_bytes_bind_to_the_correct_receiver(self):
        self.assertEqual(self.verify(self.raw[::-1]), {"matched_certified_exports": 2})
        a, b = self.raw
        wrong = [[b], [a,a,b], [(*a[:2],b[2]),(*b[:2],a[2])],
                 [a,b,("r3","extra",a[2])], [(*a[:2],a[2]+b" "),b]]
        for changes in wrong:
            with self.assertRaises(ValueError):
                self.verify(changes)
        self.assertEqual(json.loads(a[2]), json.loads(a[2]+b" "))
        with self.assertRaisesRegex(ValueError, "certifications do not match"):
            self.verify(self.raw, self.cert_bytes.replace(b"true",b"false"))

    def test_cli_refuses_to_read_truth_if_an_export_was_substituted(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            m, p, t, c, cs, ps, a, b = (base / k for k in "m p t c cs ps a b".split())
            m.write_bytes(self.manifest)
            p.write_bytes(b"[]")
            c.write_bytes(self.cert_bytes)
            a.write_bytes(self.raw[0][2])
            b.write_bytes(self.raw[1][2])
            cli = [sys.executable, "-B", str(HERE / "join_manifest.py")]
            cs.write_bytes(subprocess.check_output(cli + [
                "seal-certifications", str(m), str(c), "--with-exports"]))
            ps.write_bytes(subprocess.check_output(cli + ["seal", str(m), str(p)]))
            args = cli + ["score", str(m), str(p), str(t), str(c), "--seal", str(ps),
                          "--certification-seal", str(cs), "--check-exports",
                          "--export", "r1", "shared", str(a), "--export", "r2",
                          "shared", str(b)]
            a.write_bytes(self.raw[1][2])
            bad = subprocess.run(args, capture_output=True)
            self.assertEqual(bad.returncode, 2)
            self.assertIn(b"certified export is missing or does not match", bad.stderr)
            self.assertNotIn(b"No such file", bad.stderr)
            a.write_bytes(self.raw[0][2])
            t.write_bytes(b"[]")
            good = json.loads(subprocess.check_output(args))
            self.assertTrue(good["certification_bytes_match_saved_seal"])
            self.assertEqual(good["matched_certified_exports"], 2)
