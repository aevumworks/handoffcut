"""Compare two bounded trusted JSON value trees with an independent approval pin."""
import argparse
from decimal import Decimal, DecimalException
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES=2*1024*1024
MAX_NODES=8192
MAX_DEPTH=32


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:
            raise ValueError("duplicate key")
        result[k]=v
    return result


def bad_constant(_):
    raise ValueError("non-JSON constant")


def number(token):
    if len(token)>128:
        raise ValueError("number token budget")
    value=Decimal(token)
    if not value.is_finite():
        raise ValueError("finite number required")
    return value


def load(raw):
    if not 0<len(raw)<=MAX_BYTES:
        raise ValueError("JSON byte budget")
    obj=json.loads(raw.decode("utf-8"),object_pairs_hook=unique,
                   parse_int=number,parse_float=number,parse_constant=bad_constant)
    count=0
    stack=[(obj,0)]
    while stack:
        v,depth=stack.pop()
        count+=1
        if count>MAX_NODES or depth>MAX_DEPTH:
            raise ValueError("JSON tree budget")
        if type(v) is list:
            if len(v)>MAX_NODES:raise ValueError("JSON array budget")
            stack.extend((child,depth+1) for child in v)
        elif type(v) is dict:
            if len(v)>MAX_NODES:raise ValueError("JSON object budget")
            for key,child in v.items():
                key.encode("utf-8")
                stack.append((child,depth+1))
        elif type(v) is str:
            v.encode("utf-8")
    return obj


def differences(expected,observed):
    rows=[]
    def add(path,reason):
        rows.append({"path":path,"reason":reason})
    def walk(a,b,path):
        if type(a) is not type(b):
            add(path,"type")
        elif type(a) is list:
            for i in range(max(len(a),len(b))):
                p=path+[i]
                if i>=len(a):add(p,"extra")
                elif i>=len(b):add(p,"missing")
                else:walk(a[i],b[i],p)
        elif type(a) is dict:
            for k in sorted(a.keys()|b.keys()):
                p=path+[k]
                if k not in a:add(p,"extra")
                elif k not in b:add(p,"missing")
                else:walk(a[k],b[k],p)
        elif a!=b:
            add(path,"value")
    walk(expected,observed,[])
    return rows


def review(approved,observed,pin):
    if not re.fullmatch(r"[0-9a-f]{64}",pin) or sha(approved)!=pin:
        raise ValueError("approval digest mismatch")
    rows=differences(load(approved),load(observed))
    return {"matched":not rows,"approved_sha256":pin,"observed_sha256":sha(observed),
            "differences":rows}


def read(path):
    with path.open("rb") as f:
        return f.read(MAX_BYTES+1)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path)
    p.add_argument("observed",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    args=p.parse_args()
    try:r=review(read(args.approved),read(args.observed),args.require_approved_sha256)
    except (OSError,ValueError,TypeError,UnicodeError,DecimalException,RecursionError):
        p.exit(2,"JSON value tree evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matched"])


if __name__=="__main__":
    raise SystemExit(main())
