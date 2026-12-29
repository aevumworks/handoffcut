import unittest
from tool_quiescence_receipt import review
class TestQuiescence(unittest.TestCase):
    def test_false_cancel_and_linked_control(self):
        base=["started","cancel_request","cancel_return","settled","reported"]
        self.assertFalse(review(base,"cancelled")["qualified"])
        safe=base[:2]+["abort_observed"]+base[2:]
        self.assertTrue(review(safe,"cancelled")["qualified"])
        self.assertFalse(review(safe[:4]+["effect"]+safe[4:],"cancelled")["qualified"])
        self.assertFalse(review(safe[:-2]+["reported","settled"],"cancelled")["qualified"])
        self.assertFalse(review(safe,"success")["qualified"])
        with self.assertRaises(ValueError):review(safe+["reported"],"cancelled")
