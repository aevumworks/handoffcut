import json
import unittest
from pathlib import Path
from a2a_value_receipt import differences

class ReceiptTest(unittest.TestCase):
    def test_native_replay(self):
        rows = json.loads(Path(__file__).with_name("a2a-store-observed.json").read_text())["rows"]
        self.assertEqual(len(rows),32)
        self.assertEqual(sum(bool(differences(r["wanted"],r["database"])) for r in rows),16)
        self.assertFalse(any(differences(r["wanted"],r["memory"]) for r in rows))
    def test_recursive_types(self):
        self.assertEqual(differences({"a":[True]}, {"a":[1]}),[(("a",0),"boolean","number")])
        self.assertEqual(differences({"a":1}, {"a":1.0}),[])
        self.assertTrue(differences({"a":None},{}))
        self.assertTrue(differences([1,2],[1]))
