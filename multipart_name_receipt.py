"""Review local JSONL upload identity from independently observed MIME parts."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MAX_RECORDS=4096


def ordinary_name(value):
    return isinstance(value,str) and 0<len(value)<=512 and not any(ord(c)<32 or ord(c)==127 for c in value)


def validate_source(source):
    if not isinstance(source,dict) or not 1<=len(source)<=MAX_RECORDS:
        raise ValueError("bounded source occurrence roster")
    for key,row in source.items():
        if not isinstance(key,str) or not key or not isinstance(row,dict) or set(row)!={"source_name","sha256","media_type"}:
            raise ValueError("independent source occurrence fields")
        if not ordinary_name(row["source_name"]) or not isinstance(row["sha256"],str) or not re.fullmatch(r"[0-9a-f]{64}",row["sha256"]):
            raise ValueError("source name and digest")
        if row["media_type"]!="application/jsonl":
            raise ValueError("JSONL contract only")


def compile_aliases(source):
    validate_source(source)
    return {key:{**source[key],"wire_name":f"batch-{index:06d}.jsonl"}
            for index,key in enumerate(sorted(source),1)}


def review(plan,observed):
    if not isinstance(plan,dict) or not isinstance(observed,dict):
        raise ValueError("plan and receiver objects")
    source={}
    for key,row in plan.items():
        if not isinstance(row,dict) or set(row)!={"source_name","sha256","media_type","wire_name"} or not ordinary_name(row["wire_name"]):
            raise ValueError("approved wire name required")
        source[key]={k:row[k] for k in ("source_name","sha256","media_type")}
    validate_source(source)
    desired=[r["wire_name"] for r in plan.values()]
    if len(set(desired))!=len(desired):
        raise ValueError("approved wire names must be unique")
    unavailable=[];mismatch={};owners={}
    for key,row in plan.items():
        got=observed.get(key)
        if not isinstance(got,dict) or set(got)!={"wire_name","sha256","media_type"} or not ordinary_name(got["wire_name"]):
            unavailable.append(key);continue
        owners.setdefault(got["wire_name"],[]).append(key)
        differences=[f for f in ("wire_name","sha256","media_type") if row[f]!=got[f]]
        if differences:mismatch[key]=differences
    collisions=sorted(sorted(group) for group in owners.values() if len(group)>1)
    unexpected=sorted(observed.keys()-plan.keys())
    return {"matched":not (unavailable or mismatch or collisions or unexpected),
            "records":len(plan),"unavailable":sorted(unavailable),"mismatch":mismatch,
            "collision_ids":collisions,"unexpected":unexpected}


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate occurrence")
        out[k]=v
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path)
    p.add_argument("observed",type=Path)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        raw=a.plan.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("approved plan digest")
        result=review(json.loads(raw,object_pairs_hook=unique),json.loads(a.observed.read_bytes(),object_pairs_hook=unique))
    except (ValueError,TypeError,OSError,KeyError):
        p.exit(2,"invalid or unavailable multipart name evidence\n")
    print(json.dumps(result,sort_keys=True,ensure_ascii=True))
    return 0 if result["matched"] else 1


if __name__=="__main__":
    raise SystemExit(main())
