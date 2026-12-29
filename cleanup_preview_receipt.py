"""Compare an admitted non-executing cleanup preview with a pinned exact roster.

Opaque observation identities are not filesystem paths or authorization.
No delete, rename, write, or filesystem traversal operations are provided.
"""
import hashlib,json,re
MAX_BYTES=1024*1024
MAX_ITEMS=1000
KINDS={"session","artifact","subagent","file","directory"}
IDENT=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")

def parse(raw):
    if len(raw)>MAX_BYTES:raise ValueError("input budget")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate key")
            out[k]=v
        return out
    def bad(_):raise ValueError("nonfinite value")
    return json.loads(raw.decode("utf8"),object_pairs_hook=unique,parse_constant=bad)

def ident(value):
    return isinstance(value,str) and IDENT.fullmatch(value) is not None

def roster(rows):
    if not isinstance(rows,list) or len(rows)>MAX_ITEMS:raise ValueError("roster")
    out=set()
    for row in rows:
        if (not isinstance(row,list) or len(row)!=2 or not isinstance(row[0],str)
            or row[0] not in KINDS or not ident(row[1])):raise ValueError("identity")
        key=tuple(row)
        if key in out:raise ValueError("duplicate action")
        out.add(key)
    return out

def count(v):return type(v) is int and 0<=v<=MAX_ITEMS

def review(policy_raw,trace_raw,pin):
    digest=hashlib.sha256(policy_raw).hexdigest()
    if not isinstance(pin,str) or pin!=digest:raise ValueError("policy pin")
    p=parse(policy_raw);t=parse(trace_raw)
    if (not isinstance(p,dict) or set(p)!={"scope_id","disabled","approved_actions"}
        or not ident(p["scope_id"]) or type(p["disabled"]) is not bool):raise ValueError("policy")
    expected=roster(p["approved_actions"])
    if p["disabled"] and expected:raise ValueError("disabled policy cannot allow actions")
    if (not isinstance(t,dict) or set(t)!={"scope_id","complete","disabled","actions","failed","reported_count"}
        or not ident(t["scope_id"]) or type(t["complete"]) is not bool or type(t["disabled"]) is not bool
        or not count(t["failed"]) or not count(t["reported_count"])):raise ValueError("trace")
    actual=roster(t["actions"])
    checks={"scope_match":t["scope_id"]==p["scope_id"],"complete":t["complete"],
            "disabled_match":p["disabled"]==t["disabled"],"exact_action_roster":actual==expected,
            "no_failed_operations":t["failed"]==0,"count_matches_roster":t["reported_count"]==len(actual)}
    return {"matches":all(checks.values()),"checks":checks,"extra":len(actual-expected),"missing":len(expected-actual),
        "policy_sha256":digest,"trace_sha256":hashlib.sha256(trace_raw).hexdigest(),"deletion_authorized":False}

def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("policy",type=Path)
    p.add_argument("trace",type=Path);p.add_argument("--require-policy-sha256",required=True);a=p.parse_args()
    def read(path):
        with path.open("rb") as f:return f.read(MAX_BYTES+1)
    try:r=review(read(a.policy),read(a.trace),a.require_policy_sha256)
    except (ValueError,TypeError,OSError,RecursionError):p.exit(2,"cleanup preview evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])
if __name__=="__main__":raise SystemExit(main())
