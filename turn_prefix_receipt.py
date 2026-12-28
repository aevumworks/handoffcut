"""Exact ordered Gemini content turns across an admitted two-request tool continuation."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

MAX_BYTES=2*1024*1024


def decode(raw):
    if not isinstance(raw,bytes) or not raw or len(raw)>MAX_BYTES:
        raise ValueError("bounded JSON required")
    def pairs(rows):
        result={}
        for k,v in rows:
            if k in result:raise ValueError("duplicate JSON member")
            result[k]=v
        return result
    def invalid(_):raise ValueError("nonfinite JSON number")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)


def encode(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf8")


def turns(value):
    if not isinstance(value,list) or not 1<=len(value)<=256:
        raise ValueError("bounded content sequence required")
    for turn in value:
        if not isinstance(turn,dict) or set(turn)!={"role","parts"} or turn["role"] not in ("user","model"):
            raise ValueError("expected explicit Gemini content")
        p=turn["parts"]
        if not isinstance(p,list) or not 1<=len(p)<=256 or any(not isinstance(x,dict) or not x for x in p):
            raise ValueError("bounded nonempty parts required")
    return value


def comparison(expected,actual):
    # Canonical object serialization retains arrays and distinguishes Boolean
    # from number. Do not flatten turns or compare unordered part sets.
    a,b=[encode(t) for t in expected],[encode(t) for t in actual]
    first=next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),None)
    if first is None and len(a)!=len(b):first=min(len(a),len(b))
    return {"matched":a==b,"expected_turns":len(a),"observed_turns":len(b),
            "first_difference":first,
            "expected_sha256":hashlib.sha256(encode(expected)).hexdigest(),
            "observed_sha256":hashlib.sha256(encode(actual)).hexdigest()}


def review(contract_raw,capture_raw,pin):
    if hashlib.sha256(contract_raw).hexdigest()!=pin:
        raise ValueError("approved contract pin mismatch")
    c,o=decode(contract_raw),decode(capture_raw)
    if not isinstance(c,dict) or set(c)!={"schema","initial","continuation"} or c["schema"]!="handoffcut.turn-prefix.v1":
        raise ValueError("invalid approved contract")
    if not isinstance(o,dict) or set(o)!={"requests"} or not isinstance(o["requests"],list) or len(o["requests"])!=2:
        raise ValueError("expected two complete captured content lists")
    initial,tail=turns(c["initial"]),turns(c["continuation"])
    first,followup=[turns(r) for r in o["requests"]]
    a=comparison(initial,first);b=comparison(initial+tail,followup)
    return {"matched":a["matched"] and b["matched"],"first":a,"continuation":b}


def read(path):
    with Path(path).open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("file budget")
    return raw


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args()
    try: result=review(read(a.approved),read(a.observed),a.require_contract_sha256)
    except (OSError,ValueError,TypeError,RecursionError):
        print("Invalid or unpinned content receipt.",file=sys.stderr);return 2
    print(json.dumps(result,sort_keys=True,indent=2))
    return int(not result["matched"])


if __name__=="__main__":raise SystemExit(main())
