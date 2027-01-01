import ast,hashlib,json,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from ast_source_receipt import review
class AstReceiptTest(unittest.TestCase):
    def test_structural_controls(self):
        for source,mate,match in [
            (b"x=1\n",b"x = 1 # comment\n",True),
            (b"x=1 # type: int\n",b"x=1\n",False),
            (b"with ((a,)):\n pass",b"with (a,):\n pass",False),
            (b"with ((a,b)):\n pass",b"with (a,b):\n pass",False),
            (b"def f(x):\n return x",b"def f(x):\n return x+1",False),
            (b"f(x=1)",b"f(1)",False),
            (b"x=True",b"x=1",False),
            (b"async def f():\n async with ((a,b)):\n  pass",b"async def f():\n async with ((a, b)):\n  pass",True),
        ]:
            got=review(source,mate)
            self.assertEqual(got["matched"],match)
            self.assertEqual(got["matched"],ast.dump(ast.parse(source,type_comments=True),include_attributes=False)==ast.dump(ast.parse(mate,type_comments=True),include_attributes=False))
        self.assertEqual(review(b"with ((a,)):\n pass",b"with (a,):\n pass")["first_difference"]["path"],"root.body[0].items[0].context_expr")
    def test_cli(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"source.py";q=Path(d)/"received.py";p.write_bytes(b"x=1\n")
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            command=[sys.executable,"-S","-B",str(Path(__file__).with_name("ast_source_receipt.py")),str(p),str(q),"--require-source-sha256"]
            for text,status in [(b"x = 1\n",0),(b"x = 2\n",1),(b"x =\n",2)]:
                q.write_bytes(text);before=q.read_bytes()
                result=subprocess.run(command+[pin],capture_output=True)
                self.assertEqual(result.returncode,status,result.stderr)
                self.assertEqual(q.read_bytes(),before)
            self.assertEqual(subprocess.run(command+["0"*64],capture_output=True).returncode,2)
    def test_fixed_native_cases_and_nested_variants(self):
        root=Path(__file__).resolve().parent
        for tag,pin in [
            ("312","35cd3af2dc04a93da2a0fb47a44e5f15701b5dc99724a46b0c2af27b8740224a"),
            ("313","57b0368861d1eb2d15333897d662f55c9b5a8313118197d74b961c3c19da0377")]:
            raw=(root/f"ast-source-{tag}-observed.json").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),pin)
            rows=json.loads(raw)['records']
            self.assertEqual(len(rows),56)
            self.assertEqual(sum(not row["equivalent"] for row in rows),8)
            self.assertEqual(sum(not row["equivalent"] and row["before_items"]==row["after_items"] for row in rows),2)
            for row in rows:
                self.assertEqual(review(row["source"].encode(),row["unparsed"].encode())["matched"],row["equivalent"])
        for i in range(100):
            src=f"def f():\n with ((a, {i}, {i+1})):\n  return {i}\n".encode()
            wrong=f"def f():\n with (a, {i}, {i+1}):\n  return {i}\n".encode()
            right=f"def f():\n    with ((a,{i},{i+1})):\n        return ({i})\n".encode()
            self.assertFalse(review(src,wrong)["matched"])
            self.assertTrue(review(src,right)["matched"])

    def test_parse_only_and_encoded_sources(self):
        with TemporaryDirectory() as d:
            target=Path(d)/"never-created"
            sample=("from pathlib import Path\nPath("+repr(str(target))+").write_text('untouched')\n").encode()
            self.assertTrue(review(sample,sample)["matched"])
            self.assertFalse(target.exists())
        self.assertTrue(review(b"# coding: latin-1\nname='\xe9'\n","name = 'é'\n".encode())["matched"])
