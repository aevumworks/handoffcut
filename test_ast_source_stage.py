import hashlib,json,os,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from ast_source_stage import publish,unparse_bytes
from ast_source_receipt import review

class AstStageTest(unittest.TestCase):
    def test_actual_new_file_and_refusals(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"new.py";source=b"x=1\n";candidate=b"x = 1\n"
            self.assertTrue(publish(source,candidate,p)["published"])
            self.assertEqual(p.read_bytes(),candidate)
            with self.assertRaises(FileExistsError):publish(source,candidate,p)
            self.assertEqual(p.read_bytes(),candidate)
            bad=Path(d)/"bad.py"
            self.assertFalse(publish(source,b"x=2\n",bad)["published"])
            self.assertFalse(bad.exists())
            with self.assertRaises(SyntaxError):publish(source,b"x=\n",bad)
            self.assertFalse(bad.exists())
            self.assertFalse(list(Path(d).glob(".ast-source-*")))

    def test_competing_destination(self):
        with TemporaryDirectory() as d:
            out=Path(d)/"out.py";link=os.link
            def another_writer(src,dst):
                Path(dst).write_bytes(b"# winner\n")
                return link(src,dst)
            with patch("ast_source_stage.os.link",side_effect=another_writer):
                with self.assertRaises(FileExistsError):publish(b"x=1\n",b"x = 1\n",out)
            self.assertEqual(out.read_bytes(),b"# winner\n")
            self.assertFalse(list(Path(d).glob(".ast-source-*")))

    def test_cli(self):
        with TemporaryDirectory() as d:
            root=Path(d);source=root/"approved.py";candidate=root/"candidate.py";out=root/"new.py"
            original=b"x = 1 # formatting comment\n";source.write_bytes(original)
            candidate.write_bytes(b"x = 1\n");pin=hashlib.sha256(original).hexdigest()
            cmd=[sys.executable,"-S","-B",str(Path(__file__).with_name("ast_source_stage.py")),str(source),str(out)]
            for args,status in [(["--candidate",str(candidate),"--require-source-sha256","0"*64],2),
                                (["--unparse","--require-source-sha256",pin],0),
                                (["--candidate",str(candidate),"--require-source-sha256",pin],2)]:
                got=subprocess.run(cmd+args,capture_output=True,check=False)
                self.assertEqual(got.returncode,status,got.stderr)
                self.assertEqual(source.read_bytes(),original)
                self.assertEqual(candidate.read_bytes(),b"x = 1\n")
            self.assertEqual(out.read_bytes(),unparse_bytes(original))

    def test_fixed_native_stage(self):
        # Verify all recorded original vs native output pairs, independently of
        # whether a later interpreter's own unparser has already fixed the bug.
        rows=json.loads(Path(__file__).with_name("ast-source-312-observed.json").read_bytes())["records"]
        with TemporaryDirectory() as d:
            for i,row in enumerate(rows):
                source=row["source"].encode();candidate=(row["unparsed"]+"\n").encode();out=Path(d)/f"{i}.py"
                r=publish(source,candidate,out)
                self.assertEqual(r["published"],row["equivalent"])
                self.assertEqual(out.exists(),row["equivalent"])
                if out.exists():
                    self.assertEqual(out.read_bytes(),candidate)
                    self.assertTrue(review(source,out.read_bytes())["matched"])
            self.assertEqual(len(list(Path(d).glob("*.py"))),48)
    def test_native_unparse_stage(self):
        import ast
        tag={ (3,12):"312",(3,13):"313" }.get(sys.version_info[:2],"312")
        rows=json.loads(Path(__file__).with_name(f"ast-source-{tag}-observed.json").read_bytes())["records"]
        published=0
        with TemporaryDirectory() as d:
            for i,row in enumerate(rows):
                source=row["source"].encode();candidate=unparse_bytes(source)
                want=ast.dump(ast.parse(source,type_comments=True),include_attributes=False)==ast.dump(ast.parse(candidate,type_comments=True),include_attributes=False)
                out=Path(d)/f"{i}.py"
                result=publish(source,candidate,out)
                self.assertEqual(result["published"],want)
                self.assertEqual(out.exists(),want)
                if want:
                    published+=1
                    self.assertEqual(out.read_bytes(),candidate)
            if sys.version_info[:3] in ((3,12,16),(3,13,5)):
                self.assertEqual(published,48)
