"""Passive stage receipt for one instrumented local output observation window."""
from hashlib import sha256

def assess(*,attempt_declared,raw_before,line_before,stderr_before,delivered,expected,eof,exit_code):
    flags=(attempt_declared,raw_before,line_before,stderr_before,eof)
    if any(type(v) is not bool for v in flags) or type(exit_code) is not int:
        raise ValueError("explicit observation flags and process result required")
    if line_before and not raw_before:
        raise ValueError("a completed stdout line requires observed stdout bytes")
    if type(delivered) is not bytes or type(expected) is not bytes or len(delivered)>1024*1024 or len(expected)>1024*1024:
        raise ValueError("bounded actual and approved output bytes required")
    if raw_before:
        stage="complete_line_before_checkpoint" if line_before else "partial_stdout_before_checkpoint"
    elif attempt_declared:
        stage="declared_attempt_without_observed_stdout"
    elif stderr_before:
        stage="stderr_only_before_checkpoint"
    else:
        stage="no_stdout_evidence_before_checkpoint"
    return {"stage":stage,"raw_before_checkpoint":raw_before,"line_before_checkpoint":line_before,
            "stderr_progress_before_checkpoint":stderr_before,"producer_stdout_attempt_declared":attempt_declared,
            "stdout_bytes":len(delivered),"stdout_sha256":sha256(delivered).hexdigest(),"eof":eof,"exit_code":exit_code,
            "delivery_matches":eof and exit_code==0 and delivered==expected}

def review_trace(events,expected):
    """Reconstruct stdout bytes and validate explicit observation boundaries."""
    if type(events) is not list or not 1<=len(events)<=4096:
        raise ValueError("bounded event list required")
    data=bytearray();checkpoint=False;eof=False;exit_code=None
    raw_before=line_before=stderr_before=attempt=False
    for e in events:
        if type(e) is not dict or type(e.get("kind")) is not str:
            raise ValueError("explicit event required")
        kind=e["kind"]
        if kind=="stdout":
            if set(e)!={"kind","data_hex"} or eof or type(e["data_hex"]) is not str:
                raise ValueError("invalid stdout evidence")
            raw=e["data_hex"]
            if not raw or len(raw)%2 or len(raw)>2*(1024*1024-len(data)) or any(c not in "0123456789abcdef" for c in raw):
                raise ValueError("bounded canonical hex bytes required")
            data.extend(bytes.fromhex(raw))
            if not checkpoint:
                raw_before=True
                line_before=b"\n" in data
        elif kind=="checkpoint":
            if set(e)!={"kind"} or checkpoint or eof or exit_code is not None:
                raise ValueError("invalid observation checkpoint")
            checkpoint=True
        elif kind=="attempt":
            if set(e)!={"kind"}:raise ValueError("invalid producer declaration")
            if not checkpoint:attempt=True
        elif kind=="stderr_progress":
            if set(e)!={"kind"}:raise ValueError("invalid progress event")
            if not checkpoint:stderr_before=True
        elif kind=="stdout_eof":
            if set(e)!={"kind"} or eof:raise ValueError("duplicate stdout EOF")
            eof=True
        elif kind=="exit":
            if set(e)!={"kind","code"} or exit_code is not None or type(e["code"]) is not int:
                raise ValueError("invalid process result")
            exit_code=e["code"]
        else:raise ValueError("unsupported event")
    if not checkpoint or exit_code is None:
        raise ValueError("checkpoint or process result unavailable")
    return assess(attempt_declared=attempt,raw_before=raw_before,line_before=line_before,stderr_before=stderr_before,
                  delivered=bytes(data),expected=expected,eof=eof,exit_code=exit_code)

def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace",type=Path);p.add_argument("expected",type=Path);p.add_argument("--require-expected-sha256",required=True)
    a=p.parse_args()
    try:
        with a.trace.open("rb") as f:raw=f.read(3*1024*1024+1)
        with a.expected.open("rb") as f:expected=f.read(1024*1024+1)
        if len(raw)>3*1024*1024 or len(expected)>1024*1024 or sha256(expected).hexdigest()!=a.require_expected_sha256:
            raise ValueError("bounded approved source required")
        def unique(pairs):
            d={}
            for k,v in pairs:
                if k in d:raise ValueError("duplicate JSON key")
                d[k]=v
            return d
        report=review_trace(json.loads(raw,object_pairs_hook=unique),expected)
    except (OSError,ValueError,TypeError,RecursionError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(report,sort_keys=True))
    return int(not report["delivery_matches"])

if __name__=="__main__":raise SystemExit(main())
