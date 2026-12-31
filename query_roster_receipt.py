"""Read-only comparison of a complete, explicitly approved decoded query roster."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import parse_qsl
from queryarray_codec import expected_pairs,unique

def review(plan,wire):
    if type(plan) is not dict or set(plan)!={"fields"} or type(plan["fields"]) is not list or not 1<=len(plan["fields"])<=128:
        raise ValueError("explicit field roster required")
    names=set(); expected=[]; owner={}
    for i,row in enumerate(plan["fields"]):
        if type(row) is not dict or set(row) not in ({"name","format","values"},{"name","value"}):
            raise ValueError("explicit field required")
        name=row["name"]
        if type(name) is not str or not 1<=len(name)<=128 or "[" in name or "]" in name or name in names:
            raise ValueError("unique simple field name required")
        names.add(name)
        if "value" in row:
            value=row["value"]
            if value is not None and type(value) not in (int,bool,str):
                raise ValueError("supported scalar")
            pairs=[] if value is None else [(name,str(value).lower() if type(value) is bool else str(value))]
        else:pairs=expected_pairs(row)
        for k,_ in pairs:owner[k]=i
        expected.extend(pairs)
        if len(expected)>8192:raise ValueError("pair budget")
    if type(wire) is not str or len(wire)>1024*1024 or re.search(r"%(?![0-9A-Fa-f]{2})",wire):
        raise ValueError("bounded encoded query required")
    actual=parse_qsl(wire,keep_blank_values=True,strict_parsing=True,max_num_fields=8192,encoding="utf8",errors="strict")
    # Exact ordered pair identity is distinct from a per-field comparison.
    target=[[] for _ in plan["fields"]];received=[[] for _ in target];unexpected=0
    base={r["name"]:i for i,r in enumerate(plan["fields"])}
    for k,v in expected:target[owner[k]].append((k,v))
    for k,v in actual:
        i=base.get(k.split("[",1)[0])
        if i is None:unexpected+=1
        else:received[i].append((k,v))
    wrong=[i for i,(a,b) in enumerate(zip(target,received)) if a!=b]
    return {"match":actual==expected,"expected_pairs":len(expected),"observed_pairs":len(actual),
            "different_field_positions":wrong,"unexpected_pairs":unexpected,
            "cross_field_order_only":actual!=expected and not wrong and not unexpected}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan",type=Path);p.add_argument("query",type=Path);p.add_argument("--plan-sha256",required=True);a=p.parse_args()
    def read(path):
        with path.open("rb") as f:b=f.read(1024*1024+1)
        if len(b)>1024*1024:raise ValueError("byte budget")
        return b
    try:
        raw=read(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("plan pin")
        r=review(json.loads(raw,object_pairs_hook=unique),read(a.query).decode("utf8"))
    except (ValueError,TypeError,OSError,RecursionError):p.exit(2,"query roster evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["match"])
if __name__=="__main__":raise SystemExit(main())
