"""Run native offline OpenAI Go regression and candidate on an exact clean checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
COMMIT="36dd009932145c08117fae82661ae777d6e5bd9f"
FOCUSED="TestVectorStoreFileBatchHelper(ConcurrentUploads|PreservesReservedIDsOnFailure)$"
PARENT="TestVectorStoreFileBatchHelperPreservesReservedIDsOnFailure"
EXPECTED={"TestVectorStoreFileBatchHelperConcurrentUploads":"fail",
          PARENT+"/upload":"pass",PARENT+"/create":"fail",PARENT+"/poll":"fail"}

def command(args,cwd,timeout=240):
    return subprocess.run(args,cwd=cwd,capture_output=True,text=True,timeout=timeout)

def require(condition,message):
    if not condition:raise ValueError(message)

def results(go,checkout,pattern):
    p=command([go,"test",".","-json","-run",pattern,"-count=1"],checkout)
    outcomes={}
    for line in p.stdout.splitlines():
        try:row=json.loads(line)
        except json.JSONDecodeError:continue
        if row.get("Test") and row.get("Action") in ("pass","fail","skip"):
            outcomes[row["Test"]]=row["Action"]
    return p.returncode,outcomes

def replay(checkout,go):
    require(command(["git","rev-parse","HEAD"],checkout).stdout.strip()==COMMIT,"unexpected upstream commit")
    require(command(["git","status","--porcelain"],checkout).stdout.strip()=="","checkout must be clean")
    require(command([go,"version"],checkout).stdout.startswith("go version go1.26.0 "),"expected pinned Go")
    applied=[]
    try:
        for name in ("regression.patch","candidate.patch"):
            patch=HERE/name
            require(command(["git","apply","--check",str(patch)],checkout).returncode==0,"patch does not apply")
            require(command(["git","apply",str(patch)],checkout).returncode==0,"apply failed")
            applied.append(patch)
            if name=="regression.patch":
                baseline,b=results(go,checkout,FOCUSED)
                require(baseline==1 and {k:b.get(k) for k in EXPECTED}==EXPECTED,"baseline did not reproduce expected failures")
            else:
                repaired,c=results(go,checkout,"TestVectorStoreFileBatchHelper")
                require(repaired==0 and len(c)==36 and set(c.values())=={"pass"} and
                        all(c.get(k)=="pass" for k in EXPECTED),"candidate helper suite did not pass")
    finally:
        for patch in reversed(applied):
            require(command(["git","apply","-R",str(patch)],checkout).returncode==0,"cannot restore test checkout")
    require(command(["git","status","--porcelain"],checkout).stdout.strip()=="","checkout not restored")
    return {"upstream":COMMIT,"go":"1.26.0",
            "baseline":{k:b[k] for k in EXPECTED},"candidate":{k:c[k] for k in EXPECTED},
            "candidate_pass_entries":len(c),"checkout_restored":True,
            "patches":{n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in ("regression.patch","candidate.patch")}}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout",type=Path);p.add_argument("--go",default="go");a=p.parse_args()
    print(json.dumps(replay(a.checkout.resolve(),a.go),sort_keys=True,indent=2))
