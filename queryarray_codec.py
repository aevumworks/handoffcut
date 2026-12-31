"""Offline encoding for one explicitly approved array; no URL or request execution."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import parse_qsl,urlencode
from queryarray_presence_receipt import review as presence

def expected_pairs(plan):
    # Reuse the presence receipt's input schema validation; this empty query
    # is not an acceptance decision, only a validation of the declared plan.
    presence(plan,"")
    key,fmt=plan["name"],plan["format"]
    kept=[(i,str(v).lower() if type(v) is bool else str(v))
          for i,v in enumerate(plan["values"]) if v is not None]
    if fmt=="comma":
        if any("," in v for _,v in kept):
            raise ValueError("comma format cannot preserve a comma-bearing element")
        return [(key,",".join(v for _,v in kept))] if kept else []
    if fmt=="repeat":return [(key,v) for _,v in kept]
    if fmt=="brackets":return [(key+"[]",v) for _,v in kept]
    return [(f"{key}[{i}]",v) for i,v in kept]

def encode(plan):
    pairs=expected_pairs(plan)
    wire=urlencode(pairs,encoding="utf-8",errors="strict")
    if len(wire)>1024*1024:raise ValueError("query bound")
    if not presence(plan,wire)["match"]:raise ValueError("presence cannot be certified")
    return wire

def verify(plan,wire):
    exact=expected_pairs(plan)
    r=presence(plan,wire)
    actual=parse_qsl(wire,keep_blank_values=True,strict_parsing=True,max_num_fields=8192,encoding="utf-8",errors="strict")
    # All pairs must be expected: this codec processes a single array only.
    return {"match":r["match"] and actual==exact,"expected_pairs":len(exact),
            "observed_pairs":len(actual),"presence_match":r["match"]}

def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("duplicate plan field")
        result[k]=v
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("--require-plan-sha256",required=True)
    p.add_argument("--verify",type=Path,help="compare an existing raw query artifact; otherwise emit the query")
    a=p.parse_args()
    try:
        with a.plan.open("rb") as f:raw=f.read(1024*1024+1)
        if len(raw)>1024*1024 or hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError("plan pin")
        plan=json.loads(raw,object_pairs_hook=unique)
        if a.verify is None:
            print(encode(plan),end="")
            return 0
        with a.verify.open("rb") as f:wire=f.read(1024*1024+1)
        if len(wire)>1024*1024:raise ValueError("query bound")
        r=verify(plan,wire.decode("utf-8"))
        print(json.dumps(r,sort_keys=True));return int(not r["match"])
    except (ValueError,TypeError,OSError):p.exit(2,"query codec evidence unavailable\n")
if __name__=="__main__":raise SystemExit(main())
