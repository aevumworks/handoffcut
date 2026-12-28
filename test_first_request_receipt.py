import unittest
from first_request_receipt import compare
class FirstRequestTests(unittest.TestCase):
    def test_exact_order_and_repetition(self):
        for seq,expected in [(["red","blue"],True),(["red"],False),(["blue","red"],False),(["red","blue","blue"],False)]:
            r=compare(["red","blue"],seq)
            self.assertEqual(r["matches"],expected)
            self.assertEqual(r["approved_sha256"]==r["observed_sha256"],expected)
            self.assertFalse(r["dispatch_authorized"])
    def test_budget_and_types(self):
        for bad in [[],[False],["x"]*65,["x"*65537]]:
            with self.assertRaises(ValueError):compare(["red"],bad)
