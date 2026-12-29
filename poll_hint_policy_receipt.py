"""Check an admitted completed finite poll trace against an independent wait policy."""
import hashlib
import json
import re

MAX_MS=2_147_483_647
MAX_ROWS=10_000
MAX_BYTES=2*1024*1024

def _read(raw):
    if len(raw)>MAX_BYTES:raise ValueError("input too large")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    def reject(_):raise ValueError("nonfinite number")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=reject)

def interval(v):return type(v) is int and 1<=v<=MAX_MS

def review(policy_raw,trace_raw,pin):
    digest=hashlib.sha256(policy_raw).hexdigest()
    if not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin) or pin!=digest:
        raise ValueError("independent policy pin mismatch")
    p=_read(policy_raw);t=_read(trace_raw)
    if not isinstance(p,dict) or set(p)!={"mode","interval_ms","fallback_ms"}:raise ValueError("invalid policy")
    mode=p["mode"];fixed=p["interval_ms"];fallback=p["fallback_ms"]
    if mode=="fixed":
        if not interval(fixed) or fallback is not None:raise ValueError("invalid fixed interval")
    elif mode in ("first-hint","each-hint"):
        if fixed is not None or not interval(fallback):raise ValueError("invalid hint policy")
    else:raise ValueError("unsupported policy")
    if (not isinstance(t,dict) or set(t)!={"complete","terminal","hints_ms","waits_ms","custom_headers"}
            or type(t["complete"]) is not bool or t["terminal"] not in ("completed","unknown")):
        raise ValueError("invalid trace")
    hints=t["hints_ms"];waits=t["waits_ms"];headers=t["custom_headers"]
    if (any(not isinstance(x,list) or len(x)>MAX_ROWS for x in (hints,waits,headers))
            or any(x is not None and not interval(x) for x in hints)
            or any(not interval(x) for x in waits)
            or any(x is not None and (not isinstance(x,str) or len(x)>16) for x in headers)):
        raise ValueError("invalid observations")
    v=[]
    if not t["complete"] or t["terminal"]!="completed":v.append("coverage_unqualified")
    if len(hints)!=len(waits) or len(headers)!=len(hints)+1:v.append("incomplete_sequence")
    if mode=="fixed":expected=[fixed]*len(hints);header=str(fixed)
    elif mode=="first-hint":expected=[(hints[0] if hints[0] is not None else fallback)]*len(hints) if hints else [];header=None
    else:expected=[x if x is not None else fallback for x in hints];header=None
    wrong=[i for i,(a,b) in enumerate(zip(waits,expected)) if a!=b]
    wrong_headers=[i for i,x in enumerate(headers) if x!=header]
    if wrong:v.append("wait_policy_mismatch")
    if wrong_headers:v.append("explicit_override_mismatch")
    return {"matched":not v,"policy_sha256":digest,"trace_sha256":hashlib.sha256(trace_raw).hexdigest(),
            "violations":v,"mismatched_wait_indexes":wrong,"mismatched_header_indexes":wrong_headers,
            "polling_authorized":False,"scope":"admitted trace; not provider contract, elapsed time, request admission or proof of coverage"}

def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("policy",type=Path);p.add_argument("trace",type=Path)
    p.add_argument("--require-policy-sha256",required=True);a=p.parse_args()
    def read(path):
        with path.open("rb") as f:return f.read(MAX_BYTES+1)
    try:r=review(read(a.policy),read(a.trace),a.require_policy_sha256)
    except (ValueError,OSError,TypeError,RecursionError):p.exit(2,"poll hint evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])

if __name__=="__main__":raise SystemExit(main())
