import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from line_page_receipt import review,sha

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
    def test_cli_reports_verdict_not_payload(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);s=root/"src";o=root/"capture";s.write_bytes(SRC);o.write_bytes(raw(captured("two",2,2,3)))
            cmd=[sys.executable,"-S","-B","-m","line_page_receipt",str(s),str(o),"--require-source-sha256",PIN,"--start-line","2","--end-line","2"]
            r=subprocess.run(cmd,capture_output=True,timeout=15)
            self.assertEqual(r.returncode,0,r.stderr);self.assertNotIn(b'"content"',r.stdout);self.assertNotIn(b"two",r.stdout)
            o.write_bytes(raw(captured("two",2,2,2)))
            r=subprocess.run(cmd,capture_output=True,timeout=15);self.assertEqual(r.returncode,1)
            r=subprocess.run(cmd+["--require-source-sha256","0"*64],capture_output=True,timeout=15);self.assertEqual(r.returncode,2);self.assertFalse(r.stdout)
