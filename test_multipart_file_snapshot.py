import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from multipart_file_snapshot import prepare,MAX_SNAPSHOT


class SnapshotTests(unittest.TestCase):
    def test_snapshot_literal_and_ownership(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"generated.bin"; raw=b"prefix\nfirst\nsecond\n"
            p.write_bytes(raw); pin=hashlib.sha256(raw).hexdigest()
            for a,b in ((0,len(raw)),(7,5),(len(raw),0)):
                t=prepare(p,pin,a,b,"demo.jsonl","application/jsonl")
                self.assertEqual(t,("demo.jsonl",raw[a:a+b],"application/jsonl"))
                self.assertEqual(p.read_bytes(),raw)
            saved=prepare(p,pin,7,5,"demo.jsonl","application/jsonl")
            p.write_bytes(b"replacement")
            self.assertEqual(saved[1],raw[7:12])
            with self.assertRaises(ValueError):
                prepare(p,pin,0,1,"demo.jsonl","application/jsonl")

    def test_refusal(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"generated.bin"; p.write_bytes(b"abcdef"); pin=hashlib.sha256(p.read_bytes()).hexdigest()
            for args in ((0,7,"demo.bin","application/octet-stream"),(-1,1,"demo.bin","application/octet-stream"),
                         (True,1,"demo.bin","application/octet-stream"),(0,1,"../demo.bin","application/octet-stream"),
                         (0,1,"demo.bin","bad\nmedia"),(0,MAX_SNAPSHOT+1,"demo.bin","application/octet-stream")):
                with self.assertRaises(ValueError):prepare(p,pin,*args)
            with self.assertRaises(ValueError):prepare(Path(d),pin,0,1,"demo.bin","application/octet-stream")
if __name__=="__main__":unittest.main()
