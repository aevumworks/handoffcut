import unittest
from response_format_receipt import review
FORMAT={"type":"json_schema","name":"Example","schema":{"type":"object"}}
class FormatReceiptTests(unittest.TestCase):
    def test_silent_loss_and_correct_controls(self):
        text='{"answer":"fixture","number":7}'
        for parsed,ok in [({"answer":"fixture"},False),({"number":7,"answer":"fixture"},True),
                          ({"number":7.0,"answer":"fixture"},False),({"number":True,"answer":"fixture"},False)]:
            self.assertEqual(review(FORMAT,FORMAT,text,parsed)["matched"],ok)
    def test_request_and_result_distinct(self):
        text={"type":"text"}
        self.assertTrue(review(text,text,"plain",None)["matched"])
        self.assertFalse(review(text,FORMAT,"plain",None)["matched"])
        self.assertFalse(review(text,text,None,None)["matched"])
        self.assertFalse(review(text,text,"plain",{"answer":"plain"})["matched"])
    def test_malformed_projection(self):
        for value in ('{"a":1,"a":2}','{"a":NaN}','[]'):
            with self.assertRaises(ValueError):review(FORMAT,FORMAT,value,{})
        with self.assertRaises(ValueError):review(FORMAT,FORMAT,'{"a":1}',{"a":float("nan")})
if __name__=="__main__":unittest.main()
