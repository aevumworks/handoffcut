import unittest
from task_priority_receipt import compute,review
from task_priority_benchmark import literal,fixtures
class Priority(unittest.TestCase):
    def test_diamond(self):
        a=[{"id":"a","cost":3,"dependencies":[]},{"id":"b","cost":2,"dependencies":["a","a"]},{"id":"c","cost":4,"dependencies":["a"]},{"id":"d","cost":5,"dependencies":["b","c"]}]
        self.assertEqual([r["priority"] for r in compute(a)],[14,7,9,5])
        self.assertEqual([r["priority"] for r in compute(a,"self_extra")],[17,9,13,10])
    def test_random(self):
        for seed in range(8):
            for policy in ("once","self_extra"):
                a=fixtures(48,seed,seed%2==0);self.assertEqual(compute(a,policy),literal(a,policy))
    def test_cycles_and_unknown(self):
        for deps in (["a"],["unknown"]):
            with self.assertRaises(ValueError):compute([{"id":"a","cost":1,"dependencies":deps}])
    def test_identity(self):
        a=[{"id":"one","cost":0,"dependencies":[]},{"id":"two","cost":5,"dependencies":["one"]}]
        r=review(a,observed=[{"id":"one","priority":5},{"id":"two","priority":3}])
        self.assertEqual(r["wrong_priorities"],["two"])
if __name__=="__main__":unittest.main()
