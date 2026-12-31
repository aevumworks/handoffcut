import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from json_value_tree_file_review import review


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class FileTreeTests(unittest.TestCase):
    def test_ordinary_literal_tree(self):
        a=b'{"a":{"v":9007199254740993},"b":null,"c":[true,0],"d":"[Circular]"}'
        self.assertTrue(review(a,b'{"d":"[Circular]","c":[true,0.0],"b":null,"a":{"v":9007199254740993.00}}',sha(a))["matched"])
        b=b'{"a":{"v":9007199254740992},"c":[1,0],"d":"[Circular]"}'
        self.assertEqual(review(a,b,sha(a))["differences"],[{"path":["a","v"],"reason":"value"},{"path":["b"],"reason":"missing"},{"path":["c",0],"reason":"type"}])

    def test_invalid_evidence(self):
        a=b'{"b":null}'
        for b in (b'{"b":1,"b":2}',b'{"b":NaN}',b'{"b":"\\ud800"}',b'['*33+b'0'+b']'*33):
            with self.assertRaises(ValueError):
                review(a,b,sha(a))
        with self.assertRaises(ValueError):
            review(a,a,"0"*64)

    def test_actual_files(self):
        a=b'{"a":{"v":1},"b":{"v":1}}'
        with tempfile.TemporaryDirectory() as root:
            p,q=Path(root)/"批准 数据.json",Path(root)/"观测 数据.json"
            p.write_bytes(a)
            for b,want in ((a,0),(b'{"a":{"v":1},"b":"[Circular]"}',1),(b'{"a":1,"a":2}',2)):
                q.write_bytes(b)
                r=subprocess.run([sys.executable,"-S","-B","json_value_tree_file_review.py",str(p),str(q),"--require-approved-sha256",sha(a)],capture_output=True,timeout=15)
                self.assertEqual(r.returncode,want,r.stderr)
                self.assertEqual(p.read_bytes(),a)
                self.assertEqual(q.read_bytes(),b)
                if want<2:self.assertEqual(json.loads(r.stdout)["matched"],want==0)


if __name__=="__main__":
    unittest.main()
