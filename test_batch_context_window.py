import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from batch_context_window import cut,select_invocations,review,main

class WindowTest(unittest.TestCase):
    def test_formula_independent_repeated_drop(self):
        for total in range(81):
            for keep in (1,2,5,13):
                for batch in (1,2,3,7):
                    expected=0
                    while total-expected>=keep+batch:
                        expected+=batch
                    self.assertEqual(cut(total,keep,batch),expected)
    def test_grouped_content(self):
        groups=[["one","answer"],["two","call","result","answer"],["three","reply"],["four"]]
        self.assertEqual(select_invocations(groups,2,3),["one","answer","two","call","result","answer","three","reply","four"])
        groups.append(["five"])
        self.assertEqual(select_invocations(groups,2,3),["four","five"])
        self.assertEqual(groups[1],["two","call","result","answer"])
    def test_receipt_and_pin(self):
        plan={"keep":2,"batch":3,"invocations":["a","b","c","d","e","f"]}
        actual=[["a"],["a","b"],["a","b","c"],["a","b","c","d"],["d","e"],["d","e","f"]]
        self.assertTrue(review(plan,actual)["matched"])
        actual[-1]=["e","f"]
        self.assertEqual(review(plan,actual)["mismatch_count"],1)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"p";o=Path(d)/"o"
            raw=json.dumps(plan).encode();p.write_bytes(raw);o.write_text(json.dumps(actual))
            self.assertEqual(main([str(p),str(o),"--plan-sha256",hashlib.sha256(raw).hexdigest()]),1)
            self.assertEqual(main([str(p),str(o),"--plan-sha256","0"*64]),2)
    def test_refuse_invalid(self):
        for args in ((1,0,1),(1,1,0),(True,1,1)):
            with self.assertRaises(ValueError):cut(*args)
        with self.assertRaises(ValueError):select_invocations([[]],1,1)
        with self.assertRaises(ValueError):review({"keep":1,"batch":1,"invocations":["a","a"]},[])
