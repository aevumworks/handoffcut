import hashlib
import unittest
from exact_edit_span_receipt import review, review_delivery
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
class EditDeliveryTests(unittest.TestCase):
    def plan(self, source, spans):
        return {"source_sha256": hashlib.sha256(source).hexdigest(), "spans": spans}

    def test_same_precondition_different_output(self):
        source = b"header\nx = 1\nfooter\n"
        plan = self.plan(source, [{"start": 2, "end": 2, "old_lines": ["x = 1"], "new_lines": ["x = 2"]}])
        self.assertTrue(review_delivery(source, plan, b"header\nx = 2\nfooter\n")["matched"])
        for candidate in (source, b"header\nx = 3\nfooter\n", b"header\nx = 2\nother\n", b"header\nx = 2\nx = 2\nfooter\n", b"header\nx = 2\nfooter"):
            self.assertFalse(review_delivery(source, plan, candidate)["matched"])

    def test_spans_and_termination(self):
        for sep in (b"\n", b"\r\n"):
            for end in (b"", sep):
                source = sep.join((b"one", b"keep", b"three")) + end
                plan = self.plan(source, [{"start": 1, "end": 1, "old_lines": ["one"], "new_lines": ["new", "second"]},
                                          {"start": 3, "end": 3, "old_lines": ["three"], "new_lines": []}])
                self.assertTrue(review_delivery(source, plan, sep.join((b"new", b"second", b"keep"))+end)["matched"])
                self.assertFalse(review_delivery(source, plan, b"new\nsecond\nkeep\r")["matched"])

    def test_all_deleted_and_unchanged_unicode(self):
        source = "中文\r\n".encode()
        plan = self.plan(source, [{"start": 1, "end": 1, "old_lines": ["中文"], "new_lines": []}])
        self.assertTrue(review_delivery(source, plan, b"")["matched"])
        self.assertFalse(review_delivery(source, plan, b"\r\n")["matched"])

    def test_invalid_and_stale(self):
        source = b"one\n"
        plan = self.plan(source, [{"start": 1, "end": 1, "old_lines": ["old"], "new_lines": ["new"]}])
        self.assertFalse(review_delivery(source, plan, b"new\n")["matched"])
        with self.assertRaises(ValueError):
            review_delivery(source+b"!", plan, b"new\n")
        for bad in (b"one\r\ntwo\n", b"one\rtwo", b""):
            with self.assertRaises(ValueError):
                review_delivery(bad, self.plan(bad, plan["spans"]), b"new\n")
        plan["spans"][0]["new_lines"] = ["x\ny"]
        with self.assertRaises(ValueError):
            review_delivery(source, plan, b"")
if __name__=="__main__":unittest.main()
