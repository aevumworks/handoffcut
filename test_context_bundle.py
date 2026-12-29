import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from context_bundle import build,encode,verify,read_source_files,propose
from context_roster_receipt import sha

class ContextBundleTests(unittest.TestCase):
    def setUp(self):
        self.contents={"GEMINI.md":"中文\r\n@./a.md\n".encode(),
                       "a.md":b"   heading\n--- File: b.md ---\nnot a new record\n--- End of File: b.md ---\n",
                       "b.md":"  β\n\u2028\n".encode(),
                       "nested/empty.md":b""}
        self.raw=encode({"files":[{"path":k,"sha256":sha(v)} for k,v in self.contents.items()]})
        self.pin=sha(self.raw)

    def test_exact_content_and_order(self):
        bundle=build(self.raw,self.pin,dict(reversed(list(self.contents.items()))))
        obj=json.loads(bundle)
        self.assertEqual([d["path"] for d in obj["files"]],list(self.contents))
        self.assertEqual({d["path"]:d["text"].encode() for d in obj["files"]},self.contents)
        self.assertEqual(build(self.raw,self.pin,self.contents),bundle)
        self.assertTrue(verify(self.raw,self.pin,bundle)["matched"])
        obj["files"][1],obj["files"][2]=obj["files"][2],obj["files"][1]
        r=verify(self.raw,self.pin,encode(obj));self.assertFalse(r["matched"])
        self.assertTrue(r["membership_matched"]);self.assertTrue(r["content_matched"])
        obj=json.loads(bundle);obj["files"][0]["text"]=obj["files"][0]["text"].replace("\r\n","\n")
        r=verify(self.raw,self.pin,encode(obj));self.assertEqual(r["changed_paths"],["GEMINI.md"])
        obj=json.loads(bundle);obj["approved_roster_sha256"]="0"*64
        self.assertFalse(verify(self.raw,self.pin,encode(obj))["bundle_plan_matched"])
        self.assertFalse(verify(self.raw,self.pin,bundle+b"\n")["canonical_bundle"])
        self.assertFalse(verify(self.raw,self.pin,bundle)["execution_authorized"])

    def test_invalid_envelopes_and_source(self):
        with self.assertRaises(ValueError):build(self.raw,"0"*64,self.contents)
        with self.assertRaises(ValueError):build(self.raw,self.pin,dict(self.contents,**{"a.md":b"changed"}))
        with self.assertRaises(ValueError):build(self.raw,self.pin,dict(self.contents,**{"extra.md":b""}))
        with self.assertRaises(ValueError):verify(self.raw,self.pin,b'{"files":[],"files":[]}')
        raw=encode({"files":[{"path":"bad.md","sha256":sha(b"\xff")}]})
        with self.assertRaises(UnicodeError):build(raw,sha(raw),{"bad.md":b"\xff"})

    def test_proposal_is_not_approval_or_automatic_refresh(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);root=p/"docs";root.mkdir()
            for name,raw in self.contents.items():
                f=root/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(raw)
            names=list(self.contents)
            draft=p/"proposed.json";new_draft=p/"new.json";candidate=p/"candidate.json"
            opts=[part for name in names for part in ("--document",name)]
            cmd=[sys.executable,"-S","-B","context_bundle.py","propose",str(root),str(draft),*opts]
            result=subprocess.run(cmd,capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)
            r=json.loads(result.stdout)
            self.assertTrue(r["approval_required"]);self.assertFalse(r["execution_authorized"])
            self.assertEqual(draft.read_bytes(),self.raw)
            self.assertEqual(r["proposed_roster_sha256"],self.pin)
            self.assertEqual(propose(root,names),self.raw)
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            self.assertEqual(draft.read_bytes(),self.raw)
            compile=[sys.executable,"-S","-B","context_bundle.py","compile",str(draft),str(root),str(candidate)]
            self.assertEqual(subprocess.run(compile,capture_output=True).returncode,2)
            (root/"a.md").write_bytes(b"changed")
            self.assertEqual(subprocess.run(compile+["--require-approved-sha256",self.pin],capture_output=True).returncode,2)
            self.assertFalse(candidate.exists())
            cmd[6]=str(new_draft)
            result=subprocess.run(cmd,capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)
            new_pin=json.loads(result.stdout)["proposed_roster_sha256"]
            self.assertNotEqual(new_pin,self.pin);self.assertEqual(draft.read_bytes(),self.raw)
            compile[5]=str(new_draft)
            self.assertEqual(subprocess.run(compile+["--require-approved-sha256",self.pin],capture_output=True).returncode,2)
            self.assertFalse(candidate.exists())
            # The new exact digest must be explicitly selected after review.
            self.assertEqual(subprocess.run(compile+["--require-approved-sha256",new_pin],capture_output=True).returncode,0)
            self.assertTrue(verify(new_draft.read_bytes(),new_pin,candidate.read_bytes())["matched"])

    def test_invalid_proposal_names_are_rejected_before_opening_source(self):
        from unittest.mock import patch
        with patch("pathlib.Path.resolve",side_effect=AssertionError("source should not be touched")):
            for names in ([],["a.md","a.md"],["a.md","../b.md"],["a.md","C:/b.md"]):
                with self.assertRaises(ValueError):propose(Path("nonexistent"),names)

    def test_cli_exact_readback_and_exclusive_output(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);root=p/"docs";root.mkdir()
            for name,raw in self.contents.items():
                f=root/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(raw)
            approved=p/"approved.json";approved.write_bytes(self.raw);bundle=p/"candidate.json"
            cmd=[sys.executable,"-S","-B","context_bundle.py","compile",str(approved),str(root),str(bundle),
                 "--require-approved-sha256",self.pin]
            verify_cmd=[sys.executable,"-S","-B","context_bundle.py","verify",str(approved),str(bundle),
                        "--require-approved-sha256",self.pin]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            exact=bundle.read_bytes()
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            self.assertEqual(bundle.read_bytes(),exact)
            self.assertEqual(subprocess.run(verify_cmd,capture_output=True).returncode,0)
            obj=json.loads(exact);obj["files"].reverse();bundle.write_bytes(encode(obj))
            self.assertEqual(subprocess.run(verify_cmd,capture_output=True).returncode,1)
            for name,raw in self.contents.items():self.assertEqual((root/name).read_bytes(),raw)
            self.assertEqual(approved.read_bytes(),self.raw)
            other=p/"new.json";(root/"a.md").write_bytes(b"changed")
            cmd[7]=str(other)
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            self.assertFalse(other.exists())
