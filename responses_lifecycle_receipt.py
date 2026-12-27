"""Check projected Responses lifecycle observations, not remote settlement."""
import argparse
import hashlib
import json
from pathlib import Path

KINDS={"response.created":"ResponseCreatedEvent","response.completed":"ResponseCompletedEvent"}


def project(event):
    response=getattr(event,"response",None)
    def member(obj,name):
        return obj.get(name) if isinstance(obj,dict) else getattr(obj,name,None)
    return {"type":member(event,"type"),"class":type(event).__name__,
            "sequence":member(event,"sequence_number"),"response_class":type(response).__name__,
            "response_id":member(response,"id"),"status":member(response,"status")}


def assess(approved,observed):
    if (not isinstance(approved,dict) or set(approved)!={"response_id"} or
        not isinstance(approved["response_id"],str) or not approved["response_id"] or
        len(approved["response_id"])>256):
        raise ValueError("independently approved response identity required")
    if not isinstance(observed,list) or len(observed)>1024:
        raise ValueError("expected bounded projected lifecycle list")
    errors=[]
    kinds=[]
    last=-1
    for i,e in enumerate(observed):
        if not isinstance(e,dict) or set(e)!={"type","class","sequence","response_class","response_id","status"}:
            raise ValueError("invalid lifecycle observation")
        kind=e["type"]
        if not isinstance(kind,str) or kind not in KINDS:
            errors.append({"index":i,"reason":"unexpected_lifecycle_type"});continue
        kinds.append(kind)
        if e["class"]!=KINDS[kind] or e["response_class"]!="Response":
            errors.append({"index":i,"reason":"decoded_type_mismatch"})
        if e["response_id"]!=approved["response_id"]:
            errors.append({"index":i,"reason":"response_identity_mismatch"})
        seq=e["sequence"]
        if type(seq) is not int or seq<=last:
            errors.append({"index":i,"reason":"sequence_not_increasing"})
        else:last=seq
        expected=("queued","in_progress") if kind=="response.created" else ("completed",)
        if e["status"] not in expected:
            errors.append({"index":i,"reason":"nested_status_mismatch"})
    if kinds!=["response.created","response.completed"] or len(observed)!=2:
        errors.append({"index":None,"reason":"lifecycle_roster_mismatch"})
    return {"matches":not errors,"errors":errors,"observed_count":len(observed),
            "settlement_proven":False}


def read(path):
    with path.open("rb") as f:raw=f.read(1024*1024+1)
    if len(raw)>1024*1024:raise ValueError("input budget")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate member")
            out[k]=v
        return out
    return raw,json.loads(raw.decode("utf8"),object_pairs_hook=unique)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:
        raw,approved=read(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:raise ValueError("approval pin mismatch")
        _,observed=read(a.observed)
        result=assess(approved,observed)
    except (OSError,ValueError,TypeError,RecursionError,UnicodeError):
        p.exit(2,"unavailable: invalid or unpinned evidence\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matches"])


if __name__=="__main__":raise SystemExit(main())
