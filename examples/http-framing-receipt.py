"""Keep transport framing, drain state and application terminal evidence separate."""
import argparse
import json
from pathlib import Path

def evaluate(e):
    keys={"status","framing","declared_length","received_bytes","read_state","chunk_end_observed","terminal_delimited"}
    if not isinstance(e,dict) or set(e)!=keys:raise ValueError("exact evidence fields required")
    s,f,n,b,state,end,terminal=(e[k] for k in ("status","framing","declared_length","received_bytes","read_state","chunk_end_observed","terminal_delimited"))
    if type(s) is not int or not 100<=s<=599 or f not in ("length","chunked","close") or type(b) is not int or not 0<=b<=16*1024*1024 or state not in ("drained","read_error","stopped_early") or type(terminal) is not bool:
        raise ValueError("invalid evidence")
    if terminal and not b:raise ValueError("terminal requires observed body bytes")
    if f=="length":
        if type(n) is not int or n<0 or end is not None:raise ValueError("invalid length evidence")
    elif n is not None or (end is not None and (f!="chunked" or type(end) is not bool)):
        raise ValueError("invalid framing evidence")
    if state=="read_error":complete=False
    elif f=="length" and state=="drained":complete=(b==n)
    elif f=="length" and b>n:complete=False
    elif f=="chunked" and end is False:complete=False
    elif f=="chunked" and end is True and state=="drained":complete=True
    else:complete=None
    return {"scope":"http11_framing_and_application_terminal_observations",
            "http_status_success":200<=s<300,"client_drained_without_error":state=="drained",
            "framing_complete":complete,"terminal_delimited":terminal,
            "confirmed_transport_and_terminal":(200<=s<300 and complete is True and terminal and state=="drained")}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("evidence",type=Path);a=p.parse_args()
    try:
        with a.evidence.open("rb") as f:raw=f.read(1024*1024+1)
        if len(raw)>1024*1024:raise ValueError("byte limit")
        def unique(pairs):
            d={}
            for k,v in pairs:
                if k in d:raise ValueError("duplicate evidence member")
                d[k]=v
            return d
        r=evaluate(json.loads(raw.decode("utf8"),object_pairs_hook=unique))
    except (OSError,ValueError,TypeError,RecursionError):p.exit(2,"framing observation unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["confirmed_transport_and_terminal"])
if __name__=="__main__":raise SystemExit(main())
