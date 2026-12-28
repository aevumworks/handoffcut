"""Review one upload attempt history and independently observed receiver object."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from poll_deadline_receipt import bounded,read

MAX_SIZE=2**53-1
MAX_ROWS=10000
def uint(v,limit=MAX_SIZE):return type(v)==int and 0<=v<=limit
def digest(v):return isinstance(v,str) and re.fullmatch("[0-9a-f]{64}",v) is not None
def identity(v):return isinstance(v,str) and re.fullmatch("[A-Za-z0-9_.-]{1,128}",v) is not None
def shape(x,keys):return isinstance(x,dict) and set(x)==set(keys.split())

def review(contract_raw,obs_raw,pin):
    actual=hashlib.sha256(contract_raw).hexdigest()
    if not digest(pin) or actual!=pin:raise ValueError("approved contract pin mismatch")
    c=bounded(contract_raw);o=bounded(obs_raw)
    if not shape(c,"session size sha256") or not identity(c["session"]) or not uint(c["size"]) or not digest(c["sha256"]):raise ValueError("contract shape")
    if not shape(o,"session trace_complete attempts outcome reported_error receiver") or not identity(o["session"]) or type(o["trace_complete"])!=bool:raise ValueError("observation shape")
    rows=o["attempts"];out=o["outcome"];reported=o["reported_error"]
    if not isinstance(rows,list) or len(rows)>MAX_ROWS or out not in ("success","error","unknown"):raise ValueError("attempt budget/outcome")
    if (reported is not None and (not uint(reported,599) or reported<400)) or (out!="error" and reported is not None):raise ValueError("reported error shape")
    issues=set();errors=[];final_response=False;post_final=[]
    if o["session"]!=c["session"]:issues.add("wrong_attempt_session")
    if not o["trace_complete"]:issues.add("attempt_trace_incomplete")
    for i,row in enumerate(rows):
        if not shape(row,"command offset size status upload_status") or row["command"] not in ("upload","upload, finalize"):
            raise ValueError("attempt shape")
        off,n,status,state=row["offset"],row["size"],row["status"],row["upload_status"]
        if not uint(off) or not uint(n) or not uint(status,599) or status<200 or (state is not None and not identity(state)):raise ValueError("attempt fields")
        if off+n>c["size"]:issues.add("attempt_outside_approved_object")
        if final_response:post_final.append(i)
        if status>=400:errors.append(status)
        if 200<=status<300 and state=="final" and row["command"]=="upload, finalize":final_response=True
    if post_final:issues.add("attempt_after_successful_final_response")
    if out!="success":issues.add("uploader_not_successful")
    if out=="success" and not final_response:issues.add("missing_successful_final_response")
    receiver=o["receiver"];exact=None;covered=None;missing=None
    if receiver is None:issues.add("receiver_evidence_missing")
    else:
        if not shape(receiver,"session coverage_complete finalized ranges object_sha256") or not identity(receiver["session"]) or type(receiver["coverage_complete"])!=bool or type(receiver["finalized"])!=bool:raise ValueError("receiver shape")
        ranges=receiver["ranges"];sha=receiver["object_sha256"]
        if not isinstance(ranges,list) or len(ranges)>MAX_ROWS or (sha is not None and not digest(sha)):raise ValueError("receiver range budget")
        spans=[]
        for row in ranges:
            if not isinstance(row,list) or len(row)!=2 or not uint(row[0]) or not uint(row[1]) or not row[1] or row[0]+row[1]>MAX_SIZE:raise ValueError("range shape")
            spans.append((row[0],row[0]+row[1]))
        covered=0;last=0;in_bounds=True
        for start,end in sorted(spans):
            if start<last:raise ValueError("overlapping receiver ranges")
            if end>c["size"]:in_bounds=False
            covered+=end-start;last=end
        if not in_bounds:issues.add("receiver_outside_approved_object")
        if receiver["session"]!=c["session"]:issues.add("wrong_receiver_session")
        if not receiver["coverage_complete"]:issues.add("receiver_coverage_unknown")
        elif receiver["session"]==c["session"]:
            missing=c["size"]-covered if in_bounds else None
            if not in_bounds or covered!=c["size"]:exact=False;issues.add("receiver_coverage_mismatch")
            elif sha is None:issues.add("receiver_digest_missing")
            else:
                exact=sha==c["sha256"]
                if not exact:issues.add("receiver_digest_mismatch")
        if not receiver["finalized"]:issues.add("receiver_not_finalized")
    return {"matched":not issues and exact is True,"contract_sha256":actual,"observation_sha256":hashlib.sha256(obs_raw).hexdigest(),
            "attempt_count":len(rows),"first_error_status":errors[0] if errors else None,"last_error_status":errors[-1] if errors else None,
            "reported_error_status":reported,"reported_error_differs_from_first":bool(errors and reported is not None and errors[0]!=reported),
            "receiver_bytes_exact":exact,"receiver_observed_bytes":covered,"receiver_missing_bytes":missing,
            "post_final_attempt_indexes":post_final,"violations":sorted(issues)}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("contract",type=Path);p.add_argument("observed",type=Path);p.add_argument("--require-contract-sha256",required=True);a=p.parse_args()
    try:r=review(read(a.contract),read(a.observed),a.require_contract_sha256)
    except (ValueError,TypeError,OSError,RecursionError):p.exit(2,"upload delivery evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
