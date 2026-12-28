"""Compare approved multipart field occurrence digests with captured receiver parts."""
import argparse
import hashlib
import json
from pathlib import Path
MAX_BYTES=4*1024*1024

def sha(s):
    if type(s) is not str:raise ValueError("text field")
    return hashlib.sha256(s.encode("utf-8")).hexdigest()
def valid_digest(s):return type(s) is str and len(s)==64 and all(c in "0123456789abcdef" for c in s)
def validate(mapping,hashed):
    if type(mapping) is not dict or len(mapping)>4096:raise ValueError("field map")
    for k,vs in mapping.items():
        if type(k) is not str or not k or type(vs) is not list or not 1<=len(vs)<=4096 or any(not valid_digest(v) if hashed else type(v) is not str for v in vs):
            raise ValueError("field occurrences")
def review(contract,capture):
    if type(contract) is not dict or set(contract)!={"schema","fields","files"} or contract["schema"]!="handoffcut.multipart-fields.v1":
        raise ValueError("contract")
    if type(capture) is not dict or set(capture)!={"fields","files"}:raise ValueError("capture")
    validate(contract["fields"],True);validate(contract["files"],True)
    validate(capture["fields"],False);validate(capture["files"],True)
    observed={"fields":{k:[sha(v) for v in vs] for k,vs in capture["fields"].items()},"files":capture["files"]}
    report={}
    for kind in ("fields","files"):
        e,a=contract[kind],observed[kind]
        report[kind]={"missing":len(set(e)-set(a)),"extra":len(set(a)-set(e)),
                      "changed":sum(e[k]!=a[k] for k in set(e)&set(a))}
    return {"matched":all(not v for section in report.values() for v in section.values()),**report}
def unique(pairs):
    r={}
    for k,v in pairs:
        if k in r:raise ValueError("duplicate key")
        r[k]=v
    return r
def load(path):
    with Path(path).open("rb") as f:b=f.read(MAX_BYTES+1)
    if len(b)>MAX_BYTES:raise ValueError("input budget")
    return b,json.loads(b,object_pairs_hook=unique)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("contract");p.add_argument("captured");p.add_argument("--require-contract-sha256",required=True);a=p.parse_args()
    try:
        b,c=load(a.contract)
        if hashlib.sha256(b).hexdigest()!=a.require_contract_sha256:raise ValueError("pin")
        _,o=load(a.captured);r=review(c,o)
    except (OSError,ValueError,UnicodeError,RecursionError):p.exit(2,"multipart evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
