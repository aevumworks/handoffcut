"""Check independently observed token/score sequences per indexed choice."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

LIMIT=1024*1024


def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("duplicate JSON member")
        result[k]=v
    return result


def reject(_):
    raise ValueError("nonfinite JSON number")


def decode(raw):
    if len(raw)>LIMIT:raise ValueError("receipt byte budget")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_float=Decimal,parse_constant=reject)


def qualify(doc, *, materialize=True):
    if not isinstance(doc,dict) or set(doc)!={"choices"} or not isinstance(doc["choices"],list) or not 1<=len(doc["choices"])<=64:
        raise ValueError("explicit bounded choice roster")
    result={}
    count=0
    for choice in doc["choices"]:
        if not isinstance(choice,dict) or set(choice)!={"index","content","refusal"}:
            raise ValueError("choice projection shape")
        index=choice["index"]
        if type(index)!=int or not 0<=index<64 or index in result:
            raise ValueError("invalid or duplicate choice index")
        records={}
        for channel in ("content","refusal"):
            seq=choice[channel]
            if not isinstance(seq,list):raise ValueError("sequence expected")
            count+=len(seq)
            if count>20000:raise ValueError("token roster budget")
            rows=[] if materialize else seq
            for row in seq:
                if not isinstance(row,dict) or set(row)!={"token","bytes","logprob"}:raise ValueError("token record shape")
                token,raw,score=row["token"],row["bytes"],row["logprob"]
                if not isinstance(token,str) or len(token)>4096:raise ValueError("token text")
                token.encode("utf-8")
                if raw is not None and (not isinstance(raw,list) or len(raw)>4096 or any(type(v)!=int or not 0<=v<=255 for v in raw)):
                    raise ValueError("token byte sequence")
                if type(score) not in (int,Decimal) or not Decimal(score).is_finite() or score>0 or score<-10**9:
                    raise ValueError("finite log probability")
                if materialize:
                    rows.append((token,tuple(raw) if raw is not None else None,Decimal(score)))
            records[channel]=rows
        result[index]=records
    if sorted(result)!=list(range(len(result))):raise ValueError("consecutive indexed choice roster required")
    return result


def assess(approved,observed,pin):
    h=hashlib.sha256(approved).hexdigest()
    if not re.fullmatch("[0-9a-f]{64}",pin) or h!=pin:raise ValueError("independent token evidence pin mismatch")
    # Retain a compact approved projection, then validate the received
    # rows in full without duplicating their entire token/byte roster.
    a=qualify(decode(approved))
    b=qualify(decode(observed),materialize=False)
    def same_sequence(x,y):
        if x is None or y is None:return x is y
        return len(x)==len(y) and all(
            token==row["token"] and
            raw==(tuple(row["bytes"]) if row["bytes"] is not None else None) and
            score==row["logprob"] for (token,raw,score),row in zip(x,y))
    results=[]
    for i in sorted(a.keys()|b.keys()):
        for channel in ("content","refusal"):
            x=a.get(i,{}).get(channel)
            y=b.get(i,{}).get(channel)
            results.append({"index":i,"channel":channel,"raw_count":len(x) if x is not None else None,
                            "final_count":len(y) if y is not None else None,
                            "matches":same_sequence(x,y),"count_matches":x is not None and y is not None and len(x)==len(y)})
    return {"matches":all(x["matches"] for x in results),"approved_sha256":h,
            "observed_sha256":hashlib.sha256(observed).hexdigest(),"channels":results,
            "scope":"recorded selected token/bytes/logprob sequences only; no top alternatives or stream completeness claim"}


def read(path):
    with path.open("rb") as s:return s.read(LIMIT+1)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:r=assess(read(a.approved),read(a.observed),a.require_approved_sha256)
    except (ValueError,OSError,ArithmeticError,RecursionError):p.exit(2,"token sequence evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
