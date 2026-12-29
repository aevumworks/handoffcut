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

    def test_pair_owner_identity_and_sibling_survival(self):
        from tool_quiescence_receipt import review_pair
        a={"owner":"agent-A","call_id":"same","status":"cancelled",
           "events":["started","cancel_request","abort_observed","cancel_return","settled","reported"]}
        b={"owner":"agent-B","call_id":"same","status":"success","events":["started","effect","settled","reported"]}
        target=("agent-A","same");sibling=("agent-B","same")
        self.assertTrue(review_pair(target,sibling,[a,b])["qualified"])
        self.assertTrue(review_pair(target,sibling,[b,a])["qualified"])
        self.assertFalse(review_pair(target,sibling,[a,b|{"status":"cancelled","events":["started","abort_observed","settled","reported"]}])["qualified"])
        for rows in ([a,a],[a],[a,b|{"owner":"agent-C"}],[a,b|{"call_id":"different"}]):
            with self.assertRaises(ValueError):review_pair(target,sibling,rows)
        with self.assertRaises(ValueError):review_pair(sibling,target,[a,b])
