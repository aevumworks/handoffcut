"""Read-only candidate gate for one staged npm metadata edit; never publishes."""
import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES=2*1024*1024
REGISTRY=re.compile(r"@[A-Za-z0-9_-]+:registry=https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9_./-]*)?\Z")


def sha(raw):return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    out={}
    for key,value in pairs:
        if key in out:raise ValueError("duplicate key")
        out[key]=value
    return out


def reject_constant(_):raise ValueError("non-JSON value")


def exact_number(token):
    # No float conversion or context-dependent arithmetic; bound input size/exponent.
    if len(token)>4096:
        raise ValueError("numeric token budget")
    try:
        value=Decimal(token)
    except InvalidOperation as exc:
        raise ValueError("invalid number") from exc
    if not value.is_finite() or abs(value.as_tuple().exponent)>100000:
        raise ValueError("numeric exponent budget")
    return value


def metadata(raw,kind):
    if type(raw) is not bytes or len(raw)>MAX_BYTES:raise ValueError("bounded bytes required")
    s=raw.decode("utf8")
    if kind=="package":
        obj=json.loads(s,object_pairs_hook=unique,parse_constant=reject_constant,
                       parse_int=exact_number,parse_float=exact_number)
        if type(obj) is not dict:raise ValueError("package object required")
        return obj
    if kind!="scope-registry":
        raise ValueError("unsupported kind")
    obj={}
    for line in s.splitlines():
        if not line:continue
        # Deliberately refuse credentials, comments, arbitrary .npmrc syntax.
        if not REGISTRY.fullmatch(line) and not re.fullmatch(r"fetch-retries=[0-9]+",line):
            raise ValueError("only synthetic/public HTTPS registry mappings and fetch-retries")
        key,value=line.split("=",1)
        if key in obj:raise ValueError("duplicate config key")
        obj[key]=value
    return obj


def same(a,b):
    if type(a) is not type(b):return False
    if type(a) is dict:return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
    if type(a) is list:return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return a==b


def review(approved,current,candidate,plan,exit_code,pin):
    if sha(approved)!=pin or type(exit_code) is not int:
        raise ValueError("approved source/exit")
    if type(plan) is not dict or set(plan)!={"kind","key","value"}:
        raise ValueError("explicit edit plan")
    kind,key,value=plan["kind"],plan["key"],plan["value"]
    if type(key) is not str or type(value) is not str:
        raise ValueError("literal top-level metadata edit")
    if kind=="package":
        if key not in ("description","license","version","name"):
            raise ValueError("supported package metadata only")
    elif kind!="scope-registry" or key!="fetch-retries" or not re.fullmatch(r"[0-9]+",value):
        raise ValueError("supported config field only")
    expected=metadata(approved,kind)
    expected[key]=value
    try:
        parsed=metadata(candidate,kind)
        complete=same(expected,parsed)
        candidate_valid=True
    except (ValueError,UnicodeError,RecursionError):
        complete=candidate_valid=False
    preserved=sha(current)==pin
    return {"candidate_ready":exit_code==0 and preserved and complete,
            "producer_exit":exit_code,"original_preserved":preserved,
            "candidate_parseable":candidate_valid,"approved_change_only":complete,
            "approved_sha256":pin,"current_sha256":sha(current),"candidate_sha256":sha(candidate),
            "publication_authorized":False,"retry_authorized":False}


def read(path):
    with path.open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("byte budget")
    return raw


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("approved","current","candidate","plan"):p.add_argument(name,type=Path)
    p.add_argument("--producer-exit",type=int,required=True)
    p.add_argument("--require-approved-sha256",required=True)
    p.add_argument("--require-plan-sha256",required=True)
    a=p.parse_args()
    try:
        old,now,candidate,plan_raw=[read(getattr(a,k)) for k in ("approved","current","candidate","plan")]
        if sha(plan_raw)!=a.require_plan_sha256:raise ValueError("unapproved plan")
        r=review(old,now,candidate,json.loads(plan_raw,object_pairs_hook=unique,parse_constant=reject_constant),a.producer_exit,a.require_approved_sha256)
    except (ValueError,TypeError,OSError,UnicodeError,RecursionError):
        p.exit(2,"npm edit evidence unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["candidate_ready"])


if __name__=="__main__":
    raise SystemExit(main())
