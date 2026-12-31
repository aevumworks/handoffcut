import copy
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from byte_edit_receipt import digest, review
from byte_edit_native_trial import replay


def plan(source, *splices):
    return {"source_sha256": digest(source), "edits": [
        {"offset": offset, "old_hex": old.hex(), "new_hex": new.hex()}
        for offset, old, new in splices]}


class ByteEditTests(unittest.TestCase):
    def test_exhaustive_single_splice(self):
        checked = 0
        for width in range(5):
            for values in itertools.product((0, 10, 13), repeat=width):
                source = bytes(values)
                for a in range(width + 1):
                    for b in range(a, width + 1):
                        for new in (b"", b"X", b"\r\n"):
                            old = source[a:b]
                            if old == new:
                                continue
                            p = plan(source, (a, old, new))
                            expected = source[:a] + new + source[b:]
                            self.assertTrue(review(source, p, expected)["matched"])
                            self.assertFalse(review(source, p, expected + b"Z")["matched"])
                            checked += 1
        self.assertGreater(checked, 1000)

    def test_distinct_original_coordinates(self):
        source = b"A\r\nA\r\r\nB"
        p = plan(source, (3, b"A\r", b"LONG\r"), (7, b"B", b""))
        expected = b"A\r\nLONG\r\r\n"
        self.assertTrue(review(source, p, expected)["matched"])
        self.assertFalse(review(source, p, b"LONG\r\nA\r\r\n")["matched"])
        wrong = plan(source, (0, b"A\r\r", b"LONG"))
        self.assertEqual(review(source, wrong, expected)["old_mismatch_indices"], [0])

    def test_ambiguous_plans(self):
        source = b"abc"
        invalid = [plan(source, (0,b"a",b"A"), (0,b"",b"B")),
                   plan(source, (0,b"ab",b"A"), (1,b"b",b"B")),
                   plan(source, (3,b"x",b"X")),
                   plan(source, (0,b"a",b"a")),
                   plan(source, (True,b"b",b"B"))]
        for p in invalid:
            with self.subTest(p=p), self.assertRaises(ValueError):
                review(source, p, source)
        p = plan(source, (0,b"a",b"A"))
        p["edits"][0]["old_hex"] = "6 1"
        with self.assertRaises(ValueError):
            review(source,p,source)
        p = plan(source, (0,b"a",b"A"))
        with self.assertRaises(ValueError):
            review(b"other",p,source)

    def test_actual_replay(self):
        expected = json.loads(Path(__file__).with_name("byte-edit-native-observed.json").read_text())
        self.assertEqual(replay(), expected)
        self.assertEqual(len(expected["cases"]), 64)
        self.assertEqual(sum(c["binary_match"] for c in expected["cases"]), 64)
        self.assertEqual(sum(c["text_match"] for c in expected["cases"]), 8)
        self.assertTrue(all(c["display_lines_match"] for c in expected["cases"]))

    def test_cli_read_only_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp)/name for name in ("source","plan","delivered")]
            s = b"old\r\nold\r\r\n"
            p = json.dumps(plan(s, (5,b"old\r",b"NEW"))).encode()
            for received, pin, code in ((b"old\r\nNEW\r\n", digest(p), 0),
                                       (b"NEW\r\nold\r\r\n", digest(p), 1),
                                       (b"old\r\nNEW\r\n", "0"*64, 2)):
                before = (s,p,received)
                for path,data in zip(paths,before):
                    path.write_bytes(data)
                r = subprocess.run([sys.executable,"-S","-B","byte_edit_receipt.py",*map(str,paths),
                                    "--require-plan-sha256",pin],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertEqual(tuple(x.read_bytes() for x in paths),before)
