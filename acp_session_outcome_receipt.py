"""Compare selected ACP terminal response categories; never dispatch or retry."""
import argparse
import hashlib
import json
from pathlib import Path

CODES={0,-32002,-32602,-32603}


def load(path,pin=None):
    with Path(path).open("rb") as f:raw=f.read(65537)
    if len(raw)>65536 or (pin is not None and hashlib.sha256(raw).hexdigest()!=pin):raise ValueError("plan pin or size")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate member")
            out[k]=v
        return out
    return json.loads(raw.decode("utf8"),object_pairs_hook=unique)


def rows(doc):
    if not isinstance(doc,dict) or set(doc)!={"responses"} or not isinstance(doc["responses"],list) or len(doc["responses"])>1024:
        raise ValueError("bounded response projection")
    result={}
    for row in doc["responses"]:
        if not isinstance(row,dict) or set(row)!={"id","code"}:raise ValueError("response projection")
        i,c=row["id"],row["code"]
        if type(i) is not int or not 0<=i<2**31 or i in result or type(c) is not int or c not in CODES:
            raise ValueError("known unique response ID and code")
        result[i]=c
    return result


def review(plan,observed):
    a,b=rows(plan),rows(observed)
    if not a:raise ValueError("explicit expected response roster")
    missing=sorted(a.keys()-b.keys());extra=sorted(b.keys()-a.keys())
    changed=[dict(id=i,expected=a[i],received=b[i]) for i in sorted(a.keys()&b.keys()) if a[i]!=b[i]]
    return dict(scope="admitted_acp_session_load_response_codes",matches=not(missing or extra or changed),
                missing=missing,extra=extra,changed=changed,retry_authorized=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan");p.add_argument("observed")
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:r=review(load(a.plan,a.require_plan_sha256),load(a.observed))
    except (OSError,ValueError,TypeError,RecursionError):p.exit(2,"response evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
