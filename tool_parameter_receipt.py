"""Compare independently approved public tool parameters and local probe results."""
import argparse
import hashlib
import json
from pathlib import Path


def labels(values):
    if type(values) is not list or len(values)>256 or any(type(v) is not str or not 1<=len(v)<=256 for v in values) or len(set(values))!=len(values):
        raise ValueError("unique bounded string roster required")
    return set(values)


def evidence(doc):
    if type(doc) is not dict or set(doc)!={"properties","required","probes"}:
        raise ValueError("explicit properties, required roster and probes")
    props=labels(doc["properties"]);required=labels(doc["required"])
    if not required<=props:
        raise ValueError("required property absent from schema")
    rows=doc["probes"]
    if type(rows) is not list or not 1<=len(rows)<=256:
        raise ValueError("explicit local probe roster")
    result={}
    for row in rows:
        if (type(row) is not dict or set(row)!={"id","status","value"}
                or type(row["id"]) is not str or not 1<=len(row["id"])<=256 or row["id"] in result
                or row["status"] not in ("ok","error")
                or (row["status"]=="ok" and (type(row["value"]) is not str or len(row["value"])>4096))
                or (row["status"]=="error" and row["value"] is not None)):
            raise ValueError("explicit bound probe outcome")
        result[row["id"]]=(row["status"],row["value"])
    return props,required,result


def review(approved,observed):
    a,r,x=evidence(approved);b,s,y=evidence(observed)
    different=sorted(k for k in x.keys()&y.keys() if x[k]!=y[k])
    result={"missing_properties":sorted(a-b),"extra_properties":sorted(b-a),
            "missing_required":sorted(r-s),"extra_required":sorted(s-r),
            "missing_probes":sorted(x.keys()-y.keys()),"extra_probes":sorted(y.keys()-x.keys()),
            "different_probe_ids":different}
    return {"matched":not any(result.values()),**result}


def read(path):
    with Path(path).open("rb") as f:raw=f.read(1024*1024+1)
    if len(raw)>1024*1024:
        raise ValueError("input budget")
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError("duplicate JSON member")
            d[k]=v
        return d
    return raw,json.loads(raw.decode("utf-8"),object_pairs_hook=unique)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:
        raw,plan=read(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:
            raise ValueError("approval pin")
        _,actual=read(a.observed);result=review(plan,actual)
    except (OSError,ValueError,TypeError,RecursionError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
