"""Check declared query-array key presence without making a request."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import parse_qsl

def review(plan,wire):
    if not isinstance(plan,dict) or set(plan)!={"name","format","values"}:raise ValueError("plan fields")
    name,fmt,values=plan["name"],plan["format"],plan["values"]
    if not isinstance(name,str) or not 1<=len(name)<=128 or "[" in name or "]" in name:raise ValueError("simple key required")
    if fmt not in ("comma","repeat","indices","brackets") or not isinstance(values,list) or len(values)>4096:raise ValueError("format or array")
    if any(v is not None and type(v) not in (int,bool,str) for v in values):raise ValueError("supported primitives only")
    if not isinstance(wire,str) or len(wire)>1024*1024:raise ValueError("query bound")
    if re.search(r"%(?![0-9A-Fa-f]{2})",wire):raise ValueError("invalid percent escape")
    pairs=parse_qsl(wire,keep_blank_values=True,strict_parsing=True,max_num_fields=8192,encoding="utf-8",errors="strict")
    related=[k for k,_ in pairs if k==name or k.startswith(name+"[")]
    if fmt in ("comma","repeat"):
        conform=lambda k:k==name
    elif fmt=="brackets":
        conform=lambda k:k==name+"[]"
    else:
        conform=lambda k:bool(re.fullmatch(re.escape(name)+r"\[[0-9]+\]",k))
    wrong_forms=[k for k in related if not conform(k)]
    present=bool(related)
    expected=any(v is not None for v in values)
    return {"match":present==expected and not wrong_forms,"present":present,"expected_present":expected,"unexpected_key_forms":wrong_forms}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("query",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f:raw=f.read(1024*1024+1)
        if len(raw)>1024*1024 or hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError("plan pin")
        with a.query.open("rb") as f:wire=f.read(1024*1024+1)
        r=review(json.loads(raw),wire.decode("utf-8"))
    except (ValueError,TypeError,OSError):p.exit(2,"query evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["match"])
if __name__=="__main__":raise SystemExit(main())
