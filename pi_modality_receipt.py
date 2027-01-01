"""Read-only exact modality admission for independently approved Pi model entries."""
import argparse
import hashlib
import json
from pathlib import Path

def inputs(values):
    if type(values) is not list or not values or len(values)>32 or any(type(s) is not str or not s or len(s)>64 for s in values) or len(set(values))!=len(values):
        raise ValueError("explicit unique input types")
    return set(values)

def review(plan,config):
    if type(plan) is not list or not 1<=len(plan)<=256 or type(config) is not dict or type(config.get("providers")) is not dict:
        raise ValueError("explicit plan and Pi providers")
    seen=set();reports=[]
    for row in plan:
        if type(row) is not dict or set(row)!={"provider","id","expected_input"}:raise ValueError("model approval roster")
        provider,ident=row["provider"],row["id"]
        if any(type(s) is not str or not s or len(s)>256 for s in (provider,ident)) or (provider,ident) in seen:
            raise ValueError("unique model identity")
        seen.add((provider,ident));expected=inputs(row["expected_input"])
        p=config["providers"].get(provider)
        report={"provider":provider,"id":ident,"expected_input":sorted(expected)}
        if p is None:
            report.update({"matched":False,"reason":"missing_provider"});reports.append(report);continue
        if type(p) is not dict or type(p.get("models")) is not list or len(p["models"])>10000:raise ValueError("provider model roster")
        matches=[m for m in p["models"] if type(m) is dict and m.get("id")==ident]
        if len(matches)>1:raise ValueError("ambiguous model identity")
        if not matches:
            report.update({"matched":False,"reason":"missing_model"});reports.append(report);continue
        actual=inputs(matches[0].get("input"))
        report.update({"matched":actual==expected,"missing_input":sorted(expected-actual),"unexpected_input":sorted(actual-expected)})
        reports.append(report)
    return {"matched":all(r["matched"] for r in reports),"models":reports}

def read(path):
    with path.open("rb") as f:raw=f.read(4*1024*1024+1)
    if len(raw)>4*1024*1024:raise ValueError("file budget")
    return raw

def decode(raw):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError("duplicate key")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=unique)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("models",type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:
        raw=read(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:raise ValueError("approval pin")
        r=review(decode(raw),decode(read(a.models)))
    except (ValueError,OSError,TypeError,RecursionError):p.exit(2,"Pi modality evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
