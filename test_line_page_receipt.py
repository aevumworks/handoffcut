import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from line_page_receipt import review,review_sequence,sha

SRC=b"one\r\ntwo\r\nthree\r\n"
PIN=sha(SRC)

def raw(v):return json.dumps(v,sort_keys=True).encode()
def captured(text,lo,hi,next_,total=4,truncated=True):
    return {"content":text,"originalLineCount":total,"linesShown":[lo,hi],"isTruncated":truncated,"suggested_next":next_}

class LinePageReceiptTests(unittest.TestCase):
    def test_positive_and_seven_negative_values(self):
        base=captured("two",2,2,3)
        self.assertTrue(review(SRC,raw(base),PIN,2,2)["matched"])
        for change in ({"content":"six"},{"suggested_next":2},{"suggested_next":None},{"originalLineCount":3},
                       {"linesShown":[1,1]},{"linesShown":[3,2]},{"linesShown":[5,5]}):
            with self.subTest(change=change):
                self.assertFalse(review(SRC,raw(dict(base,**change)),PIN,2,2)["matched"])
    def test_end_and_empty_line_are_distinct_from_no_progress(self):
        r=review(SRC,raw(captured("",4,4,None)),PIN,4)
        self.assertTrue(r["matched"]);self.assertTrue(r["selected_text_exact"]);self.assertEqual(r["state"],"end_of_source")
        r=review(SRC,raw(captured("",4,4,5)),PIN,4)
        self.assertTrue(r["selected_text_exact"]);self.assertFalse(r["matched"])
        r=review(SRC,raw(captured("",5,4,5)),PIN,5)
        self.assertFalse(r["reported_range_valid"]);self.assertEqual(r["state"],"request_out_of_range")
        self.assertIsNone(r["expected_next"])
        r=review(SRC,raw(captured("two",2,2,3)),PIN,2,page_limit=1)
        self.assertTrue(r["matched"])
    def test_shortened_line_not_continuable_and_refused_conventions(self):
        r=review(SRC,raw(captured("t...",2,2,3)),PIN,2,2)
        self.assertEqual(r["state"],"content_differs");self.assertIsNone(r["expected_next"])
        with self.assertRaises(ValueError):review(SRC,raw(captured("two",2,2,3)),"0"*64,2,2)
        with self.assertRaises(ValueError):review(SRC,raw(captured("two",2,2,3)),PIN,True,2)
        for src in (b"\xef\xbb\xbfabc",b"a\rb"):
            with self.assertRaises(ValueError):review(src,raw(captured("",1,1,None,total=1)),sha(src))
    def test_sequence_coverage_independent_of_continuation(self):
        def page(lo,hi,text,next_):
            return {"start_line":lo,"end_line":hi,"page_limit":2000,"observation":captured(text,lo,hi,next_)}
        a=page(1,2,"one\ntwo",3);b=page(3,4,"three\n",None)
        def inspect(pages,complete=True):
            return review_sequence(SRC,raw({"capture_complete":complete,"pages":pages}),PIN)
        ok=inspect([a,b]);self.assertTrue(ok["matched"]);self.assertTrue(ok["observed_order_contiguous"])
        bad=page(3,4,"three\n",5);r=inspect([a,bad])
        self.assertTrue(r["supplied_content_exact_once"]);self.assertFalse(r["matched"]);self.assertEqual(r["continuation_mismatches"],1)
        r=inspect([a,a]);self.assertEqual((r["missing_lines"],r["duplicate_lines"]),(2,2));self.assertFalse(r["matched"])
        self.assertEqual(r["first_missing_spans"],[[3,4]]);self.assertEqual(r["first_duplicate_spans"],[[1,2]])
        r=inspect([a,page(3,4,"short",None)]);self.assertEqual(r["nonexact_pages"],1);self.assertEqual(r["verified_lines"],2)
        r=inspect([a,b],False);self.assertTrue(r["supplied_content_exact_once"]);self.assertFalse(r["matched"])
        r=inspect([b,a]);self.assertTrue(r["matched"]);self.assertFalse(r["observed_order_contiguous"])
        r=inspect([]);self.assertFalse(r["matched"]);self.assertEqual(r["missing_lines"],4)

    def test_sequence_span_cap_and_explicit_scope(self):
        src="\n".join(str(i) for i in range(40)).encode()
        pages=[]
        for i in range(1,40,2):
            pages.append({"start_line":i,"end_line":i,"page_limit":2000,
                          "observation":captured(str(i-1),i,i,i+1,total=40)})
        roster=raw({"capture_complete":True,"pages":pages})
        r=review_sequence(src,roster,sha(src))
        self.assertEqual(r["missing_lines"],20);self.assertEqual(r["missing_span_count"],20)
        self.assertEqual(len(r["first_missing_spans"]),16);self.assertTrue(r["locations_truncated"])
        with self.assertRaises(ValueError):review_sequence(src,roster,"0"*64)
        with self.assertRaises(ValueError):review_sequence(src,raw({"pages":pages}),sha(src))
        with self.assertRaises(ValueError):review_sequence(src,raw({"capture_complete":True,"pages":pages*13}),sha(src))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);s=root/"src";o=root/"capture";s.write_bytes(src);o.write_bytes(roster)
            cmd=[sys.executable,"-S","-B","-m","line_page_receipt",str(s),str(o),"--require-source-sha256",sha(src),"--sequence"]
            a=subprocess.run(cmd,capture_output=True,timeout=10);self.assertEqual(a.returncode,1)
            self.assertEqual(json.loads(a.stdout),r)
            a=subprocess.run(cmd+["--start-line","1"],capture_output=True,timeout=10);self.assertEqual(a.returncode,2)
    def test_cli_reports_verdict_not_payload(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);s=root/"src";o=root/"capture";s.write_bytes(SRC);o.write_bytes(raw(captured("two",2,2,3)))
            cmd=[sys.executable,"-S","-B","-m","line_page_receipt",str(s),str(o),"--require-source-sha256",PIN,"--start-line","2","--end-line","2"]
            r=subprocess.run(cmd,capture_output=True,timeout=15)
            self.assertEqual(r.returncode,0,r.stderr);self.assertNotIn(b'"content"',r.stdout);self.assertNotIn(b"two",r.stdout)
            o.write_bytes(raw(captured("two",2,2,2)))
            r=subprocess.run(cmd,capture_output=True,timeout=15);self.assertEqual(r.returncode,1)
            r=subprocess.run(cmd+["--require-source-sha256","0"*64],capture_output=True,timeout=15);self.assertEqual(r.returncode,2);self.assertFalse(r.stdout)
