"""Distinguish absent, null and explicit string values at approved JSON paths."""
import argparse
import hashlib
import json
from pathlib import Path

MAX_BYTES=4*1024*1024


def unique(pairs):
    obj={}
    for k,v in pairs:
        if k in obj:
            raise ValueError("duplicate key")
        obj[k]=v
    return obj


def invalid_constant(_):
    raise ValueError("nonfinite JSON")


def load(path):
    with Path(path).open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("JSON budget")
    return raw,json.loads(raw,object_pairs_hook=unique,parse_constant=invalid_constant)


def inspect(root,path):
    value=root
    for i,key in enumerate(path):
        last=i==len(path)-1
        if type(key) is str:
            if type(value) is not dict:
                return "parent_unavailable",None
            if key not in value:
                return ("absent" if last else "parent_unavailable"),None
            value=value[key]
        else:
            if type(value) is not list or key>=len(value):
                return "parent_unavailable",None
            value=value[key]
    if value is None:
        return "null",None
    if type(value) is str:
        return "string",value
    if type(value) is dict:
        return "object",None
    return "other",None


def review(contract,body):
    if (type(contract) is not dict or set(contract)!={"schema","checks"}
            or contract["schema"]!="handoffcut.json-field-presence.v1"):
        raise ValueError("contract shape")
    checks=contract["checks"]
    if type(checks) is not list or not 1<=len(checks)<=256:
        raise ValueError("expected 1-256 explicit checks")
    if type(body) is not dict:
        raise ValueError("JSON object required")
    seen=set();rows=[]
    for ordinal,check in enumerate(checks):
        if type(check) is not dict or set(check) not in ({"path","state"},{"path","state","value"}):
            raise ValueError("check shape")
        path=check["path"]; expected=check["state"]
        if (type(path) is not list or not 1<=len(path)<=32
                or any(not ((type(k) is str and len(k)<=1024) or
                            (type(k) is int and 0<=k<4096)) for k in path)):
            raise ValueError("typed path")
        if tuple(path) in seen:
            raise ValueError("duplicate path")
        seen.add(tuple(path))
        if expected not in ("absent","null","string","object"):
            raise ValueError("state")
        if expected=="absent" and type(path[-1]) is not str:
            raise ValueError("absent applies to an object member only")
        if expected=="string":
            if type(check.get("value")) is not str or len(check["value"])>65536:
                raise ValueError("explicit string value required")
        elif "value" in check:
            raise ValueError("value is only supported for string checks")
        observed,text=inspect(body,path)
        matched=expected==observed and (expected!="string" or text==check["value"])
        rows.append({"ordinal":ordinal,"expected":expected,"observed":observed,"matched":matched})
    return {"matched":all(x["matched"] for x in rows),"checks":rows,
            "matched_count":sum(x["matched"] for x in rows)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract");p.add_argument("body")
    p.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args()
    try:
        raw,c=load(a.contract)
        if hashlib.sha256(raw).hexdigest()!=a.require_contract_sha256:
            raise ValueError("contract pin")
        _,b=load(a.body)
        result=review(c,b)
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError):
        p.exit(2,"JSON presence evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
