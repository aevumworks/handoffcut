"""Execute the committed, exact portable kit outside the checkout."""
import json,subprocess,tempfile,zipfile,hashlib
from pathlib import Path
from build_memory_evidence_zip import ROOT,build,FILES
def main():
    data=(ROOT/"examples/memory-evidence-kit/memory-evidence.zip").read_bytes()
    assert data==build()
    with tempfile.TemporaryDirectory(prefix="memory gate ") as d:
        root=Path(d)
        with zipfile.ZipFile(ROOT/"examples/memory-evidence-kit/memory-evidence.zip") as z:
            assert z.namelist()==sorted(FILES);z.extractall(root)
        fixture=root/"examples/memory-evidence-demo";plan=fixture/"plan.json";raw=plan.read_bytes()
        pin=hashlib.sha256(raw).hexdigest()
        for name,status,exit_code in (("matching","pass",0),("missing","review",1),("wrongSource","review",1),("incomplete","unavailable",2)):
            r=subprocess.run(["node","memory_evidence_receipt.mjs",str(plan),str(fixture/(name+".json")),"--require-plan-sha256",pin],cwd=root,capture_output=True,text=True,encoding="utf-8",timeout=20)
            assert r.returncode==exit_code,r.stderr
            assert json.loads(r.stdout)["status"]==status
            assert "confirmed Friday" not in r.stdout
        assert plan.read_bytes()==raw
    print("Extracted kit: all four cases and exact source bytes verified")
if __name__=="__main__":main()
