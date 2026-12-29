"""Run actual compiler/receiver CLIs against an ordered fictional document bundle."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def enc(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
def run():
    docs={"GEMINI.md":"根指令\r\n@./a.md\n".encode(),
          "a.md":b"  fictional note\n--- File: b.md ---\nordinary text\n--- End of File: b.md ---\n",
          "b.md":"β\n\u2028\n".encode(),"empty.md":b""}
    plan=enc({"files":[{"path":name,"sha256":sha(raw)} for name,raw in docs.items()]})
    with tempfile.TemporaryDirectory(prefix="context-bundle-fictional-") as d:
        p=Path(d);root=p/"docs";root.mkdir()
        for name,raw in docs.items():(root/name).write_bytes(raw)
        a=p/"approved.json";a.write_bytes(plan);b=p/"bundle.json"
        cli=[sys.executable,"-S","-B",str(ROOT/"context_bundle.py")]
        compile=cli+["compile",str(a),str(root),str(b),"--require-approved-sha256",sha(plan)]
        verify=cli+["verify",str(a),str(b),"--require-approved-sha256",sha(plan)]
        rows=[]
        def check(label,argv,expected):
            result=subprocess.run(argv,capture_output=True,timeout=20)
            if result.returncode!=expected:raise ValueError("unexpected CLI verdict: "+label)
            rows.append({"case":label,"exit":result.returncode})
        check("compile",compile,0)
        original=b.read_bytes();obj=json.loads(original)
        if {x["path"]:x["text"].encode("utf8") for x in obj["files"]}!=docs:raise ValueError("content mismatch")
        check("readback",verify,0)
        check("exclusive_output",compile,2)
        if b.read_bytes()!=original:raise ValueError("output overwritten")
        obj["files"][1],obj["files"][2]=obj["files"][2],obj["files"][1]
        b.write_bytes(enc(obj));check("same_bytes_reordered",verify,1)
        obj=json.loads(original);obj["files"][0]["text"]=obj["files"][0]["text"].replace("\r\n","\n")
        b.write_bytes(enc(obj));check("newline_change",verify,1)
        b.write_bytes(original+b"\n");check("noncanonical_bundle",verify,1)
        b.write_bytes(original);check("restored",verify,0)
        if a.read_bytes()!=plan or any((root/name).read_bytes()!=raw for name,raw in docs.items()):
            raise ValueError("source changed")
        return {"cases":rows,"bundle_sha256":sha(original),"source_bytes":sum(map(len,docs.values())),
                "source_and_plan_unchanged":True,"execution_authorized":False}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
