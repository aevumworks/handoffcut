"""Actual proposal/approval boundary in a fictional local workflow."""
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
    docs={"GEMINI.md":"root 中文\r\n".encode(),"a.md":b"alpha\n","b.md":b"beta\n"}
    order=["GEMINI.md","b.md","a.md"]
    # Independent approval fixture; the proposal's returned hash alone is not approval.
    first=enc({"files":[{"path":name,"sha256":sha(docs[name])} for name in order]})
    with tempfile.TemporaryDirectory(prefix="context-proposal-fictional-") as d:
        p=Path(d);root=p/"docs";root.mkdir()
        for name,raw in docs.items():(root/name).write_bytes(raw)
        old,new,bundle=p/"old.json",p/"new.json",p/"bundle.json"
        cli=[sys.executable,"-S","-B",str(ROOT/"context_bundle.py")]
        calls=[]
        def check(case,args,status):
            r=subprocess.run(cli+args,capture_output=True,timeout=20)
            if r.returncode!=status:raise ValueError("unexpected CLI outcome: "+case)
            calls.append({"case":case,"exit":status})
            return json.loads(r.stdout) if status==0 else None
        options=[v for name in order for v in ("--document",name)]
        old_propose=["propose",str(root),str(old),*options]
        r=check("propose",old_propose,0)
        if old.read_bytes()!=first or r["proposed_roster_sha256"]!=sha(first) or r["approval_required"] is not True:
            raise ValueError("proposal does not match independently specified roster")
        check("proposal_cannot_overwrite",old_propose,2)
        cmd=["compile",str(old),str(root),str(bundle)]
        check("missing_approval",cmd,2)
        # Source edit after proposal: previously approved bytes cannot silently refresh.
        (root/"b.md").write_bytes(b"revised beta\n")
        check("stale_source",cmd+["--require-approved-sha256",sha(first)],2)
        if bundle.exists():raise ValueError("stale compile created output")
        second=enc({"files":[{"path":name,"sha256":sha(b"revised beta\n" if name=="b.md" else docs[name])} for name in order]})
        r=check("new_proposal",["propose",str(root),str(new),*options],0)
        if new.read_bytes()!=second or r["proposed_roster_sha256"]!=sha(second) or old.read_bytes()!=first:
            raise ValueError("approval snapshot changed")
        updated=["compile",str(new),str(root),str(bundle)]
        check("old_approval_does_not_apply",updated+["--require-approved-sha256",sha(first)],2)
        check("explicit_new_approval",updated+["--require-approved-sha256",sha(second)],0)
        check("independent_verification",["verify",str(new),str(bundle),"--require-approved-sha256",sha(second)],0)
        check("old_roster_refused",["verify",str(old),str(bundle),"--require-approved-sha256",sha(first)],1)
        if old.read_bytes()!=first or new.read_bytes()!=second:raise ValueError("proposal overwritten")
        return {"cases":calls,"old_proposal_sha256":sha(first),"new_proposal_sha256":sha(second),
                "old_proposal_preserved":True,"explicit_new_approval_required":True,"execution_authorized":False}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
