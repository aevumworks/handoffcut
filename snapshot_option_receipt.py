"""Verify selected snapshot policy declaration/origin; not snapshot contents or execution."""
import argparse
import hashlib
import json
from pathlib import Path

BACKENDS={"local","remote","noop"}
ORIGINS={"run","run_options","client","default"}


def load(path,pin=None):
    with Path(path).open("rb") as f:raw=f.read(65537)
    if len(raw)>65536 or (pin is not None and hashlib.sha256(raw).hexdigest()!=pin):
        raise ValueError("evidence bound or pin")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate member")
            out[k]=v
        return out
    return json.loads(raw.decode("utf8"),object_pairs_hook=unique)


def rows(doc):
    if not isinstance(doc,dict) or set(doc)!={"cases"} or not isinstance(doc["cases"],list) or not 1<=len(doc["cases"])<=1024:
        raise ValueError("bounded case roster")
    out={}
    for r in doc["cases"]:
        if not isinstance(r,dict) or set(r)!={"id","backend","origin"}:raise ValueError("case fields")
        k,b,o=r["id"],r["backend"],r["origin"]
        if not isinstance(k,str) or not 1<=len(k)<=256 or k in out or b not in BACKENDS or o not in ORIGINS:
            raise ValueError("case declaration")
        out[k]=(b,o)
    return out


def review(plan,observed):
    a,b=rows(plan),rows(observed)
    missing=sorted(a.keys()-b.keys());extra=sorted(b.keys()-a.keys())
    backend=sorted(k for k in a.keys()&b.keys() if a[k][0]!=b[k][0])
    origin=sorted(k for k in a.keys()&b.keys() if a[k][1]!=b[k][1])
    return dict(scope="selected_snapshot_option_projection",matches=not(missing or extra or backend or origin),
                missing=missing,extra=extra,backend_changed=backend,origin_changed=origin,
                snapshot_storage_proven=False,dispatch_authorized=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan");p.add_argument("observed")
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:r=review(load(a.plan,a.require_plan_sha256),load(a.observed))
    except (OSError,ValueError,TypeError,RecursionError):p.exit(2,"snapshot option evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
