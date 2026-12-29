"""Read-only candidate gate for one staged npm metadata edit; never publishes."""
import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import sys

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



def emit_package_candidate(approved,plan,pin):
    """Produce only a new byte-preserving candidate, never edit the source."""
    if sha(approved)!=pin or type(plan) is not dict or set(plan)!={"kind","key","value"}:
        raise ValueError("approved source and plan required")
    key,value=plan["key"],plan["value"]
    if plan["kind"]!="package" or key not in ("description","license","version","name") or type(value) is not str:
        raise ValueError("one top-level package string edit required")
    obj=metadata(approved,"package")
    if key in obj and type(obj[key]) is not str:
        raise ValueError("existing field must be a string")
    if key in obj and obj[key]==value:
        return approved
    source=approved.decode("utf8")
    decoder=json.JSONDecoder(object_pairs_hook=unique,parse_int=exact_number,
                             parse_float=exact_number,parse_constant=reject_constant)
    def skip(i):
        while i<len(source) and source[i] in " \t\r\n":
            i+=1
        return i
    # The full source was already validated, including duplicate keys.
    # Scan only the root object, using the JSON decoder to skip entire values.
    pos=skip(0)+1
    last_end=pos
    literal=json.dumps(value,ensure_ascii=True)
    candidate=None
    while source[skip(pos)]!="}":
        name,end=decoder.raw_decode(source,skip(pos))
        start=skip(skip(end)+1)
        _,end=decoder.raw_decode(source,start)
        if name==key:
            candidate=source[:start]+literal+source[end:]
            break
        last_end=end
        pos=skip(end)
        if source[pos]==",":
            pos+=1
        else:
            break
    if key not in obj:
        # Insert after the last value (or after { in an empty object).
        insertion=("," if obj else "")+json.dumps(key)+":"+literal
        candidate=source[:last_end]+insertion+source[last_end:]
    if candidate is None:raise ValueError("field span not found")
    raw=candidate.encode("utf8")
    if not review(approved,approved,raw,plan,0,pin)["candidate_ready"]:
        raise ValueError("candidate failed independent semantic review")
    return raw


def emit_main(argv):
    p=argparse.ArgumentParser(description="Emit one new package candidate without rewriting unrelated bytes")
    for name in ("approved","plan","candidate"):p.add_argument(name,type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    p.add_argument("--require-plan-sha256",required=True)
    a=p.parse_args(argv)
    try:
        approved,plan_raw=read(a.approved),read(a.plan)
        if sha(plan_raw)!=a.require_plan_sha256:raise ValueError("unapproved plan")
        plan=json.loads(plan_raw,object_pairs_hook=unique,parse_constant=reject_constant)
        raw=emit_package_candidate(approved,plan,a.require_approved_sha256)
        if read(a.approved)!=approved:raise ValueError("source changed")
        # Exclusive creation: existing files, symlinks and the input cannot be overwritten.
        with a.candidate.open("xb") as output:
            output.write(raw)
        if read(a.candidate)!=raw or read(a.approved)!=approved:
            raise ValueError("candidate/source readback mismatch")
        print(json.dumps({"candidate_sha256":sha(raw),"approved_sha256":sha(approved),
                          "plan_sha256":sha(plan_raw),"publication_authorized":False},sort_keys=True))
        return 0
    except (ValueError,TypeError,OSError,UnicodeError,RecursionError):
        p.exit(2,"npm candidate was not verified; inspect any newly created output\n")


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
    raise SystemExit(emit_main(sys.argv[2:]) if sys.argv[1:2]==["--emit-package"] else main())
