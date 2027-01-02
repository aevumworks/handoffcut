import json
from pathlib import Path
import unittest
from a2a_value_receipt import differences

class TypedJSONEvidence(unittest.TestCase):
    def test_native_captures(self):
        for tag, release in (("2048","2.0.48"),("2110","2.1.10")):
            lines = Path(__file__).with_name(f"typed-json-{tag}-observed.jsonl").read_text().splitlines()
            self.assertEqual(json.loads(lines[0])["sqlalchemy"],release)
            rows = [json.loads(line) for line in lines[1:]]
            self.assertEqual(len(rows),96)
            standard = [r for r in rows if r["column"]=="standard"]
            strict = [r for r in rows if r["column"]=="strict"]
            self.assertEqual(len(standard),48)
            self.assertEqual(len(strict),48)
            self.assertEqual(sum(bool(differences(r["wanted"],r["actual"])) for r in standard),16)
            for row in strict:
                self.assertFalse(differences(row["wanted"],row["actual"]))
                self.assertEqual(row["updates"], int(bool(differences(row["before"],row["wanted"]))))
