from pathlib import Path
import json
import unittest
from default_factory_receipt import review

class FactoryReceiptTests(unittest.TestCase):
    def row(self):
        return {"properties":["title","display"],"required":["title"],"status":"returned","output":"夜雨","handler_calls":1}
    def test_expected_and_silent_default_difference(self):
        expected=self.row()
        self.assertTrue(review(expected,dict(expected))["accepted"])
        actual=dict(expected,output="UNTITLED")
        self.assertEqual(review(expected,actual)["differences"],["output"])
    def test_invocation_and_shape_checked_independently(self):
        expected=self.row()
        for changes,field in [({"handler_calls":2},"handler_calls"),({"required":["title","display"]},"required"),({"properties":["title","caption"]},"properties")]:
            actual=dict(expected,**changes)
            self.assertEqual(review(expected,actual)["differences"],[field])
        actual=dict(expected,status="factory-error",output=None,handler_calls=0)
        self.assertEqual(review(expected,actual)["differences"],["handler_calls","output","status"])
    def test_invalid_receipts(self):
        expected=self.row()
        for changes in ({"required":["unknown"]},{"handler_calls":True},{"properties":["title","title"]},{"status":"factory-error"},{"output":{"text":"x"}}):
            with self.assertRaises(ValueError): review(expected,dict(expected,**changes))
        with self.assertRaises(ValueError): review(expected,{})
    def test_native_archived_observations(self):
        for tag,version in (("3761","3.76.1"),("377","3.77.0")):
            path=Path(__file__).parent/"examples"/f"openai-default-factory-{tag}.json"
            data=json.loads(path.read_text())
            self.assertEqual(data["openai"],version)
            self.assertEqual(data["pydantic"],"2.14.4")
            families=list(data["families"].values())
            for key,total in (("scenarios",30),("decorated_exact",18),("explicit_exact",30),("decorated_silent_wrong",3),("decorated_factory_errors",9),("both_reject_invalid",4)):
                self.assertEqual(sum(x[key] for x in families),total)
            self.assertEqual(len(data["differences"]),12)
            for row in data["differences"]:
                self.assertFalse(review(row["expected"],row["decorated"])["accepted"])
                self.assertTrue(review(row["expected"],row["explicit"])["accepted"])
