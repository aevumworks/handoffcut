import unittest
from query_roster_receipt import review
class RosterTests(unittest.TestCase):
    def test_complete_order_and_presence(self):
        p={"fields":[{"name":"a","format":"comma","values":[]},{"name":"b","format":"repeat","values":["","x"]},{"name":"m","value":"–"}]}
        good="b=&b=x&m=%E2%80%93"
        self.assertTrue(review(p,good)["match"])
        self.assertEqual(review(p,"a=&"+good)["different_field_positions"],[0])
        self.assertTrue(review(p,"m=%E2%80%93&b=&b=x")["cross_field_order_only"])
        self.assertEqual(review(p,good+"&stray=y")["unexpected_pairs"],1)
        self.assertEqual(review(p,"b=x&b=&m=%E2%80%93")["different_field_positions"],[1])
    def test_refusals(self):
        for p in ({"fields":[{"name":"a","value":"x"},{"name":"a","value":None}]},
                  {"fields":[{"name":"a","format":"comma","values":["x,y"]}]}):
            with self.assertRaises(ValueError):review(p,"")
        with self.assertRaises(ValueError):review({"fields":[{"name":"x","value":"a"}]},"x=%ZZ")
