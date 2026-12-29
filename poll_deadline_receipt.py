"""Verify admitted independent sequential poll observations against a pinned deadline."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES=2*1024*1024
MAX_ATTEMPTS=10000
MAX_TIMEOUT=24*60*60*10**9
MAX_TIME=7*MAX_TIMEOUT

def bounded(raw):
    if len(raw)>MAX_BYTES:raise ValueError("JSON budget")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate member")
            out[k]=v
        return out
    def reject(_):raise ValueError("nonfinite value")
    return json.loads(raw.decode("utf8"),object_pairs_hook=unique,parse_constant=reject)

def uint(v,limit=MAX_TIME):
    return type(v)==int and 0<=v<=limit

def review(contract_raw,trace_raw,pin):
    actual_pin=hashlib.sha256(contract_raw).hexdigest()
    if not re.fullmatch("[0-9a-f]{64}",pin) or pin!=actual_pin:raise ValueError("approved deadline pin mismatch")
    contract=bounded(contract_raw);obs=bounded(trace_raw)
    if not isinstance(contract,dict) or set(contract)!={"operation_id","timeout_ns","max_attempts","require_remaining_budget"}:
        raise ValueError("explicit deadline contract required")
    ident=contract["operation_id"];deadline=contract["timeout_ns"];limit=contract["max_attempts"];require=contract["require_remaining_budget"]
    if not isinstance(ident,str) or not 1<=len(ident)<=128 or not uint(deadline,MAX_TIMEOUT) or not deadline or not uint(limit,MAX_ATTEMPTS) or not limit or type(require)!=bool:
        raise ValueError("bounded deadline contract")
    if not isinstance(obs,dict) or set(obs)!={"operation_id","complete","attempts","terminal"} or type(obs["complete"])!=bool:
        raise ValueError("explicit observation coverage")
    if not isinstance(obs["operation_id"],str) or not 1<=len(obs["operation_id"])<=128:
        raise ValueError("observed identity")
    attempts=obs["attempts"];term=obs["terminal"]
    if not isinstance(attempts,list) or len(attempts)>MAX_ATTEMPTS or not isinstance(term,dict) or set(term)!={"status","at_ns"}:
        raise ValueError("bounded observations and explicit terminal")
    status=term["status"];at=term["at_ns"]
    if status not in ("done","failed","timeout","attempt_limit","external_guard","unknown") or not uint(at):
        raise ValueError("terminal shape")
    violations=set();late=[];budget=[];post_terminal=[];previous=0;seen_terminal=None
    if obs["operation_id"]!=ident:violations.add("wrong_operation")
    if not obs["complete"]:violations.add("coverage_incomplete")
    if len(attempts)>limit:violations.add("attempt_limit_exceeded")
    for i,row in enumerate(attempts):
        if not isinstance(row,dict) or set(row)!={"start_ns","end_ns","state","remaining_ns"}:
            raise ValueError("attempt shape")
        start,end,state,remaining=row["start_ns"],row["end_ns"],row["state"],row["remaining_ns"]
        if not uint(start) or start<previous or start>at or (remaining is not None and not uint(remaining,MAX_TIMEOUT)):
            raise ValueError("invalid sequential timing")
        if seen_terminal is not None:post_terminal.append(i)
        if start>=deadline:late.append(i)
        if remaining is None:
            if require:budget.append(i)
        elif remaining<=0 or remaining>max(0,deadline-start):budget.append(i)
        if end is None:
            if i!=len(attempts)-1 or state!="unknown":raise ValueError("only final unfinished attempt supported")
            violations.add("unfinished_attempt")
            previous=start
            continue
        if not uint(end) or not start<=end<=at or state not in ("pending","done","failed"):
            raise ValueError("attempt completion shape")
        if state in ("done","failed") and seen_terminal is None:seen_terminal=(state,end)
        previous=end
    if late:violations.add("request_at_or_after_deadline")
    if budget:violations.add("transport_budget_unqualified")
    if post_terminal:violations.add("request_after_terminal_response")
    if status in ("done","failed"):
        if seen_terminal is None or seen_terminal[0]!=status:violations.add("terminal_response_mismatch")
        if at>=deadline or (seen_terminal is not None and seen_terminal[1]>=deadline):violations.add("late_terminal_acceptance")
    elif status=="timeout":
        if at<deadline:violations.add("premature_timeout")
        if seen_terminal is not None and seen_terminal[1]<deadline:violations.add("timely_terminal_discarded")
    elif status=="attempt_limit":
        if len(attempts)!=limit or at>=deadline or seen_terminal is not None:violations.add("invalid_attempt_limit")
    else:violations.add("unqualified_terminal")
    return {"matched":not violations,"contract_sha256":actual_pin,"trace_sha256":hashlib.sha256(trace_raw).hexdigest(),
            "attempts":len(attempts),"late_request_indexes":late,"unqualified_budget_indexes":budget,
            "post_terminal_indexes":post_terminal,"violations":sorted(violations),"reported_status":status,
            "scope":"admitted complete sequential observations; not remote cancellation, execution or proof of captured coverage"}

def review_wire_admission(contract_raw,trace_raw,pin):
    """Review logical fetches and independently captured wire starts; not settlement."""
    actual_pin=hashlib.sha256(contract_raw).hexdigest()
    if not isinstance(pin,str) or pin!=actual_pin:raise ValueError("approved wire admission pin mismatch")
    p=bounded(contract_raw);t=bounded(trace_raw)
    if (not isinstance(p,dict) or set(p)!={"operation_id","timeout_ns","max_fetches","max_wire_attempts","require_remaining_budget"}
        or not isinstance(p["operation_id"],str) or not 1<=len(p["operation_id"])<=128
        or not uint(p["timeout_ns"],MAX_TIMEOUT) or not p["timeout_ns"]
        or not uint(p["max_fetches"],MAX_ATTEMPTS) or not p["max_fetches"]
        or not uint(p["max_wire_attempts"],MAX_ATTEMPTS) or not p["max_wire_attempts"]
        or type(p["require_remaining_budget"]) is not bool):raise ValueError("explicit wire policy")
    if (not isinstance(t,dict) or set(t)!={"operation_id","complete","fetches","wire_attempts"}
        or not isinstance(t["operation_id"],str) or not 1<=len(t["operation_id"])<=128
        or type(t["complete"]) is not bool):raise ValueError("explicit observation coverage")
    fs=t["fetches"];ws=t["wire_attempts"];deadline=p["timeout_ns"]
    if any(not isinstance(x,list) or len(x)>MAX_ATTEMPTS for x in (fs,ws)):raise ValueError("observation budget")
    violations=set();late=[];budget=[];prior_end=0
    if t["operation_id"]!=p["operation_id"]:violations.add("wrong_operation")
    if not t["complete"]:violations.add("coverage_incomplete")
    if len(fs)>p["max_fetches"]:violations.add("fetch_limit_exceeded")
    if len(ws)>p["max_wire_attempts"]:violations.add("wire_limit_exceeded")
    for f in fs:
        if not isinstance(f,dict) or set(f)!={"start_ns","end_ns","remaining_ns"}:raise ValueError("fetch shape")
        start,end,left=f["start_ns"],f["end_ns"],f["remaining_ns"]
        if not uint(start) or not uint(end) or not prior_end<=start<=end or not uint(left,MAX_TIMEOUT):
            raise ValueError("fetch interval")
        if start>=deadline:violations.add("fetch_at_or_after_deadline")
        if not 0<left<=max(0,deadline-start):violations.add("fetch_budget_unqualified")
        prior_end=end
    previous=-1;previous_fetch=-1
    for i,w in enumerate(ws):
        if not isinstance(w,dict) or set(w)!={"fetch_index","start_ns","read_timeout_ns"}:raise ValueError("wire shape")
        n,start,left=w["fetch_index"],w["start_ns"],w["read_timeout_ns"]
        if not uint(n,MAX_ATTEMPTS) or n>=len(fs) or n<previous_fetch or not uint(start) or start<previous:
            raise ValueError("wire ordering")
        if not fs[n]["start_ns"]<=start<=fs[n]["end_ns"]:raise ValueError("wire outside fetch interval")
        if left is not None and not uint(left,MAX_TIMEOUT):raise ValueError("wire timeout declaration")
        if start>=deadline:late.append(i)
        if left is None:
            if p["require_remaining_budget"]:budget.append(i)
        elif not 0<left<=max(0,deadline-start):budget.append(i)
        previous=start;previous_fetch=n
    if late:violations.add("wire_at_or_after_deadline")
    if budget:violations.add("wire_read_budget_unqualified")
    return {"matched":not violations,"contract_sha256":actual_pin,"trace_sha256":hashlib.sha256(trace_raw).hexdigest(),
            "logical_fetches":len(fs),"wire_attempts":len(ws),"late_wire_indexes":late,
            "unqualified_wire_budget_indexes":budget,"violations":sorted(violations),
            "scope":"admitted sequential starts and declared read timeout, not elapsed timeout, settlement, retry permission or proof of coverage"}

def read(path):
    with path.open("rb") as f:return f.read(MAX_BYTES+1)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract",type=Path);p.add_argument("trace",type=Path);p.add_argument("--require-contract-sha256",required=True);p.add_argument("--wire-admission",action="store_true");a=p.parse_args()
    try:r=(review_wire_admission if a.wire_admission else review)(read(a.contract),read(a.trace),a.require_contract_sha256)
    except (ValueError,TypeError,OSError,RecursionError):p.exit(2,"poll deadline evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
