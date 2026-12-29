import hashlib
import unittest
from exact_edit_span_receipt import review
class EditSpanTests(unittest.TestCase):
    def test_operator_literal_and_indents(self):
        for old in ("    x = subtotal - fee","    x = subtotal + tax","        x = subtotal + fee"):
            source=b'def f():\n    x = subtotal + fee\n'
            plan={"source_sha256":hashlib.sha256(source).hexdigest(),"spans":[{"start":2,"end":2,"old_lines":[old]}]}
            r=review(source,plan,[{"start":2,"end":2}]);self.assertFalse(r["matched"]);self.assertEqual(r["literal_span_mismatches"],1)
    def test_range_count_and_exact(self):
        source=b'x = 1\r\nx = 1\r\n';plan={"source_sha256":hashlib.sha256(source).hexdigest(),"spans":[{"start":1,"end":1,"old_lines":["x = 1"]}]}
        self.assertTrue(review(source,plan,[{"start":1,"end":1}])["matched"])
        self.assertFalse(review(source,plan,[{"start":1,"end":1},{"start":2,"end":2}])["matched"])
        self.assertFalse(review(source,plan,[])["matched"])
        with self.assertRaises(ValueError):review(source+b"\n",plan,[])
    def test_invalid_ranges(self):
        source=b'x\n';plan={"source_sha256":hashlib.sha256(source).hexdigest(),"spans":[{"start":1,"end":1,"old_lines":["x"]}]}
        with self.assertRaises(ValueError):review(source,plan,[{"start":True,"end":1}])
if __name__=="__main__":unittest.main()
