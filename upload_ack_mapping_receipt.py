"""Review caller-retained input/object acknowledgments against independent observations."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from poll_deadline_receipt import bounded,read


def sha(raw):return hashlib.sha256(raw).hexdigest()


def ident(value):return isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",value) is not None


def review(approved_raw,observed_raw,pin):
    if not isinstance(pin,str) or sha(approved_raw)!=pin:raise ValueError("approved roster pin mismatch")
    p=bounded(approved_raw);o=bounded(observed_raw)
    if (not isinstance(p,dict) or set(p)!={"input_ids"} or not isinstance(p["input_ids"],list)
            or not 1<=len(p["input_ids"])<=4096 or not all(ident(i) for i in p["input_ids"])
            or len(set(p["input_ids"]))!=len(p["input_ids"])):
        raise ValueError("bounded unique input roster required")
    if (not isinstance(o,dict) or set(o)!={"trace_complete","reference","caller_at_return","caller_final"}
            or o["trace_complete"] is not True):
        raise ValueError("complete scoped observation required")
    approved=set(p["input_ids"])
    for name in ("reference","caller_at_return","caller_final"):
        m=o[name]
        if (not isinstance(m,dict) or len(m)>4096 or not all(ident(k) and ident(v) for k,v in m.items())
                or not m.keys()<=approved or len(set(m.values()))!=len(m)):
            raise ValueError("invalid or ambiguous input/object mapping")
    a,b,c=(o[k] for k in ("reference","caller_at_return","caller_final"))
    missing=len(a.keys()-b.keys());unexpected=len(b.keys()-a.keys())
    changed=sum(a[k]!=b[k] for k in a.keys()&b.keys())
    stable=b==c
    return {"matched":not(missing or unexpected or changed) and stable,
            "approved_inputs":len(approved),"reference_mappings":len(a),"caller_mappings":len(b),
            "missing_mappings":missing,"unexpected_mappings":unexpected,"different_object_ids":changed,
            "caller_journal_stable":stable,"contract_sha256":pin,
            "remote_rollback_proven":False,"retry_authorized":False,
            "scope":"identity of declared acknowledged response mappings, not remote existence, cleanup, or retry"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-roster-sha256",required=True);a=p.parse_args()
    try:r=review(read(a.approved),read(a.observed),a.require_roster_sha256)
    except (ValueError,TypeError,OSError,UnicodeError,RecursionError):p.exit(2,"upload acknowledgment mapping unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])


if __name__=="__main__":raise SystemExit(main())
