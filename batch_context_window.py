"""Explicit batch-stable invocation windows, independent of model APIs."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

LIMIT=4*1024*1024

def cut(total,keep,batch):
    if any(type(x) is not int for x in (total,keep,batch)) or total<0 or not 1<=keep<=10000 or not 1<=batch<=10000:
        raise ValueError("bounded nonnegative total and positive keep/batch")
    return max(0,total-keep)//batch*batch

def select_invocations(groups,keep,batch):
    if not isinstance(groups,list) or any(not isinstance(g,list) or not g for g in groups):
        raise ValueError("explicit nonempty invocation groups required")
    # Caller defines group boundaries, including any required tool results.
    return [item for group in groups[cut(len(groups),keep,batch):] for item in group]

def validate(plan):
    if not isinstance(plan,dict) or set(plan)!={"keep","batch","invocations"}:
        raise ValueError("plan shape")
    ids=plan["invocations"]
    if not isinstance(ids,list) or not 1<=len(ids)<=10000 or any(type(i) is not str or not i or len(i)>128 for i in ids) or len(set(ids))!=len(ids):
        raise ValueError("unique ordered invocation IDs required")
    cut(len(ids),plan["keep"],plan["batch"])
    return ids

def review(plan,observed):
    ids=validate(plan)
    if not isinstance(observed,list) or len(observed)!=len(ids):
        raise ValueError("ordered request roster required")
    mismatches=[]
    mismatch_count=0
    for n,row in enumerate(observed,1):
        expected=ids[cut(n,plan["keep"],plan["batch"]):n]
        if not isinstance(row,list) or any(type(x) is not str for x in row):
            raise ValueError("observed invocation IDs required")
        if row!=expected:
            mismatch_count+=1
            if len(mismatches)<128:
                mismatches.append({"turn":n,"expected":expected[:32],"actual":row[:32],"expected_count":len(expected),"actual_count":len(row)})
    return {"matched":mismatch_count==0,"turns":len(ids),"mismatch_count":mismatch_count,"mismatches":mismatches}

def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key]=value
    return result

def read(path):
    with path.open("rb") as stream:
        raw=stream.read(LIMIT+1)
    if len(raw)>LIMIT:
        raise ValueError("input byte budget")
    return raw

def main(args=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path)
    p.add_argument("observed",type=Path)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args(args)
    try:
        data=read(a.plan)
        if hashlib.sha256(data).hexdigest()!=a.plan_sha256:
            raise ValueError("plan digest")
        report=review(json.loads(data,object_pairs_hook=unique),json.loads(read(a.observed),object_pairs_hook=unique))
        print(json.dumps(report))
        return 0 if report["matched"] else 1
    except (OSError,ValueError,TypeError,RecursionError) as exc:
        print(json.dumps({"unavailable":str(exc)}))
        return 2

if __name__=="__main__":
    sys.exit(main())
