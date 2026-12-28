"""Check observed notices against explicit latest-item snapshot readiness."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES=1024*1024
MAX_STEPS=10000


def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("duplicate JSON member")
        result[key]=value
    return result

def reject(_):raise ValueError("nonfinite JSON value")

def decode(raw):
    if len(raw)>MAX_BYTES:raise ValueError("byte limit")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=reject)

def ident(x):
    return isinstance(x,str) and 1<=len(x)<=128


def expected(trace):
    if not isinstance(trace,dict) or set(trace) not in ({"steps"},{"steps","revision_policy"}) or not isinstance(trace["steps"],list) or not 1<=len(trace["steps"])<=MAX_STEPS:
        raise ValueError("bounded explicit observation trace")
    versioned="revision_policy" in trace
    if versioned and trace["revision_policy"]!="per-scope-monotonic":raise ValueError("unknown revision policy")
    highwater={}
    previous=None
    notices=[]
    for i,row in enumerate(trace["steps"]):
        if not isinstance(row,dict) or row.get("state") not in ("unavailable","omitted","present"):
            raise ValueError("explicit availability state required")
        state,scope=row["state"],row.get("scope")
        if scope is not None and not ident(scope):raise ValueError("scope")
        if state!="present":
            if set(row)!={"scope","state"}:raise ValueError("unknown snapshot must not declare known contents")
            continue
        if not ident(scope) or set(row)!=({"scope","state","latest","eligible","revision"} if versioned else {"scope","state","latest","eligible"}):
            raise ValueError("known snapshot shape")
        latest,eligible=row["latest"],row["eligible"]
        if latest is not None and not ident(latest):raise ValueError("latest item identity")
        if type(eligible)!=bool or (latest is None and eligible):
            raise ValueError("explicit eligibility for present latest item")
        if versioned:
            rev=row["revision"]
            if type(rev)!=int or not 0<=rev<=2**53-1:raise ValueError("portable snapshot revision")
            old=highwater.get(scope)
            if old is not None:
                if rev<old[0]:continue  # stale response cannot rewind the baseline
                if rev==old[0] and (latest,eligible)!=old[1:]:raise ValueError("conflicting current revision")
            highwater[scope]=(rev,latest,eligible)
        # First actual reading is a silent baseline. An unavailable
        # or omitted scope never impersonates a known-empty snapshot.
        if previous is not None and previous[0]==scope and latest is not None and latest!=previous[1] and eligible:
            notices.append({"step":i,"scope":scope,"id":latest})
        previous=(scope,latest)
    return notices


def actual(doc,max_step):
    if not isinstance(doc,dict) or set(doc)!={"notices"} or not isinstance(doc["notices"],list) or len(doc["notices"])>MAX_STEPS:
        raise ValueError("bounded independently observed notices")
    for row in doc["notices"]:
        if (not isinstance(row,dict) or set(row)!={"step","scope","id"} or type(row["step"])!=int
            or not 0<=row["step"]<max_step or not ident(row["scope"]) or not ident(row["id"])):
            raise ValueError("notice identity")
    return doc["notices"]


def review(trace_raw,observed_raw,pin):
    digest=hashlib.sha256(trace_raw).hexdigest()
    if not re.fullmatch("[0-9a-f]{64}",pin) or digest!=pin:raise ValueError("independent trace pin mismatch")
    trace=decode(trace_raw)
    a=expected(trace)
    b=actual(decode(observed_raw),len(trace["steps"]))
    # Compare per-step occurrence content/order, retaining duplicates.
    # Do not infer delivery merely from a platform request or seen cursor.
    # Linear grouping for large traces.
    def group(seq):
        out={}
        for row in seq:out.setdefault(row["step"],[]).append((row["scope"],row["id"]))
        return out
    ga,gb=group(a),group(b)
    changed=sorted(i for i in ga.keys()|gb.keys() if ga.get(i,[])!=gb.get(i,[]))
    return {"matched":a==b,"trace_sha256":digest,"observed_sha256":hashlib.sha256(observed_raw).hexdigest(),
            "steps":len(trace["steps"]),"expected_notices":len(a),"observed_notices":len(b),
            "different_steps":changed,"order_matches":a==b if not changed else None,
            "scope":"latest-item request occurrence policy; not notification delivery or unseen intermediate items"}


def read(p):
    with p.open("rb") as f:return f.read(MAX_BYTES+1)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-trace-sha256",required=True)
    a=p.parse_args()
    try:r=review(read(a.trace),read(a.observed),a.require_trace_sha256)
    except (ValueError,TypeError,OSError,RecursionError):p.exit(2,"observation evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
