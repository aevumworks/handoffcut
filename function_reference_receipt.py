"""Check a captured function-reference-only update against exact approved identities."""
import argparse
import hashlib
import json
from pathlib import Path

MAX_BYTES = 1024*1024
MAX_REFERENCES = 4096


def decode(raw):
    if len(raw)>MAX_BYTES:
        raise ValueError("input budget exceeded")
    def unique(pairs):
        obj={}
        for key,value in pairs:
            if key in obj:
                raise ValueError("duplicate JSON member")
            obj[key]=value
        return obj
    def invalid(_):
        raise ValueError("non-JSON number")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=invalid)


def project(value):
    """Closed supported subset: exact function identity in add.reference / remove."""
    if not isinstance(value,dict) or not value or set(value)-{"add","remove"}:
        raise ValueError("unsupported reference-update envelope")
    rows=[]
    for op in ("remove","add"):
        records=value.get(op,[])
        if not isinstance(records,list) or len(records)>MAX_REFERENCES:
            raise ValueError("invalid reference roster")
        for entry in records:
            if op=="add":
                if not isinstance(entry,dict) or set(entry)!={"reference"}:
                    raise ValueError("unsupported addition")
                entry=entry["reference"]
            if (not isinstance(entry,dict) or set(entry)-{"type","name","namespace"}
                    or entry.get("type")!="function" or "name" not in entry):
                raise ValueError("unsupported function reference")
            fields=[entry["name"]]+([entry["namespace"]] if "namespace" in entry else [])
            if any(not isinstance(x,str) or not 1<=len(x)<=256
                   or any(0xD800<=ord(c)<=0xDFFF for c in x) for x in fields):
                raise ValueError("invalid function identity")
            # Missing namespace differs from every present namespace.
            rows.append((op,entry.get("namespace"),entry["name"]))
    if len(rows)>MAX_REFERENCES:
        raise ValueError("reference budget exceeded")
    return rows


def review(approval_raw,observed_raw,pin):
    if hashlib.sha256(approval_raw).hexdigest()!=pin:
        raise ValueError("approval pin mismatch")
    approved=project(decode(approval_raw))
    if not approved or len(approved)!=len(set(approved)):
        raise ValueError("invalid approved roster")
    try:
        actual=project(decode(observed_raw))
    except (ValueError,UnicodeError,RecursionError):
        return {"matched":False,"dispatch_authorized":False,"function_reference_shape":False,"reason":"unsupported_or_malformed","approved_count":len(approved)}
    if len(actual)!=len(set(actual)):
        reason="duplicate_reference"
    elif actual!=approved:
        reason="identity_or_operation_differs"
    else:
        reason="exact_reference_roster"
    return {"matched":reason=="exact_reference_roster","dispatch_authorized":False,"function_reference_shape":True,
            "reason":reason,"approved_count":len(approved),"observed_count":len(actual)}


def bounded(path):
    with path.open("rb") as f:
        return f.read(MAX_BYTES+1)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approval",type=Path);parser.add_argument("observation",type=Path)
    parser.add_argument("--require-approval-sha256",required=True)
    a=parser.parse_args()
    try:
        r=review(bounded(a.approval),bounded(a.observation),a.require_approval_sha256)
    except (OSError,ValueError,UnicodeError,RecursionError):
        parser.exit(2,"Approved reference evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matched"])


if __name__=="__main__":
    raise SystemExit(main())
