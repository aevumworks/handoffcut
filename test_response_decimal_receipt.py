import unittest
from response_format_receipt import review
FMT={"type":"json_schema","name":"Fixture","schema":{"type":"object"}}
CASES=[
 ("decimal-rounded",'{"v":0.10000000000000001}',{"v":0.1},True,False),
 ("large-exponent",'{"v":9007199254740993e0}',{"v":9007199254740992.0},True,False),
 ("underflow",'{"v":1e-400}',{"v":0.0},True,False),
 ("ordinary",'{"v":0.1}',{"v":0.1},True,True),
 ("equal-spelling",'{"v":1e-1}',{"v":0.1},True,True),
 ("scale",'{"v":1.2000}',{"v":1.2},True,True),
 ("large-int",'{"v":9007199254740993}',{"v":9007199254740993},True,True),
 ("type",'{"v":1}',{"v":1.0},False,False),
 ("boolean",'{"v":true}',{"v":1},False,False),
 ("negative-float-zero",'{"v":-0.0}',{"v":0.0},False,False),
 ("nested-rounded",'{"v":[{"x":0.10000000000000001}]}',{"v":[{"x":0.1}]},True,False),
 ("nested-equal",'{"v":[{"x":1e-1}]}',{"v":[{"x":0.1}]},True,True),
]
class ExactDecimalTests(unittest.TestCase):
    def test_default_and_opt_in(self):
        for label,text,value,default,strict in CASES:
            with self.subTest(label=label):
                ordinary=review(FMT,FMT,text,value)
                exact=review(FMT,FMT,text,value,exact_decimal=True)
                self.assertEqual(ordinary["matched"],default)
                self.assertEqual(exact["matched"],strict)
                self.assertNotIn("decimal_value_matches_raw",ordinary)
                self.assertEqual(exact["parsed_matches_raw"],ordinary["parsed_matches_raw"])
    def test_wire_and_plain_no_result(self):
        t={"type":"text"}
        self.assertIsNone(review(t,t,"literal",None,exact_decimal=True)["decimal_value_matches_raw"])
        self.assertIsNone(review(FMT,FMT,None,None,exact_decimal=True)["decimal_value_matches_raw"])
        self.assertTrue(review(t,t,"literal",None,exact_decimal=True)["matched"])
        self.assertFalse(review(FMT,t,'{"v":1}',{"v":1},exact_decimal=True)["matched"])
    def test_invalid_and_bounds(self):
        for raw in ('{"v":1,"v":1}','{"v":Infinity}','{"v":1e999999999}'):
            with self.assertRaises(ValueError):review(FMT,FMT,raw,{"v":1},exact_decimal=True)
        with self.assertRaises(ValueError):review(FMT,FMT,'{"v":1}',{"v":float("nan")},exact_decimal=True)
        with self.assertRaises(ValueError):review(FMT,FMT,'{"v":1}',{"v":1},exact_decimal="yes")
if __name__=="__main__":unittest.main()
