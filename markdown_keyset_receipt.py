"""Audit invented unique marker values and exact key sets in a Markdown delivery."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

MARK=re.compile(r"(?<![A-Za-z0-9_])MARK_[0-9]+_[0-9]+_END(?![A-Za-z0-9_])")
def review(records,output):
    if not isinstance(records,list) or not 1<=len(records)<=1000:raise ValueError("record roster")
    values=[]
    for row in records:
        if not isinstance(row,dict) or not 1<=len(row)<=100 or any(not isinstance(k,str) or len(k)>256 or MARK.search(k) for k in row):
            raise ValueError("bounded keys without marker tokens")
        if any(not isinstance(v,str) or not MARK.fullmatch(v) or len(v)>64 for v in row.values()):
            raise ValueError("explicit fixture marker values")
        values.extend(row.values())
    if len(set(values))!=len(values):raise ValueError("unique markers")
    if not isinstance(output,str) or len(output)>8*1024*1024:raise ValueError("output bound")
    counts=Counter(MARK.findall(output))
    expected=set(values)
    uniform=all(set(row)==set(records[0]) for row in records)
    table=output.lstrip().startswith("|")
    missing=[v for v in values if counts[v]==0]
    duplicate=[v for v in values if counts[v]>1]
    extra=sorted(set(counts)-expected)
    wrong_table=table and not uniform
    return {"match":not (missing or duplicate or extra or wrong_table),
            "missing":missing,"duplicate":duplicate,"extra":extra,
            "uniform_keysets":uniform,"table_rendered":table,"heterogeneous_table":wrong_table}

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON key")
        d[k]=v
    return d

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("output",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f:raw=f.read(8*1024*1024+1)
        if len(raw)>8*1024*1024 or hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError("plan pin")
        with a.output.open("rb") as f:wire=f.read(8*1024*1024+1)
        r=review(json.loads(raw,object_pairs_hook=unique),wire.decode("utf-8"))
    except (OSError,ValueError,TypeError):p.exit(2,"marker evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["match"])
if __name__=="__main__":raise SystemExit(main())
