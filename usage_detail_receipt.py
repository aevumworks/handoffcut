"""Review selected Chat Completion usage counters, not billing or account quotas."""
import argparse,hashlib,json
from pathlib import Path
from endpoint_completion_receipt import load

def review(plan_raw,wire_raw,pin):
    if hashlib.sha256(plan_raw).hexdigest()!=pin:raise ValueError("approved identity pin")
    plan=load(plan_raw);body=load(wire_raw)
    if type(plan) is not dict or set(plan)!={"id","model"} or any(type(v) is not str or not 1<=len(v)<=256 for v in plan.values()):
        raise ValueError("explicit response identity required")
    if type(body) is not dict or body.get("object")!="chat.completion":
        raise ValueError("expected chat completion envelope")
    changed=[];unknown=[];counts={}
    if any(body.get(k)!=v for k,v in plan.items()):changed.append("response_identity")
    usage=body.get("usage")
    if usage is None:
        unknown.append("usage_null" if "usage" in body else "usage_absent")
    elif type(usage) is not dict:
        changed.append("usage_type")
    else:
        def number(obj,k,label):
            if k not in obj:unknown.append(label+"_absent");return
            v=obj[k]
            if v is None:unknown.append(label+"_null");return
            if type(v) is not int or not 0<=v<=10**9:changed.append(label+"_invalid");return
            counts[label]=v
        for k in ("prompt_tokens","completion_tokens","total_tokens"):
            number(usage,k,k)
        if all(k in counts for k in ("prompt_tokens","completion_tokens","total_tokens")) and counts["prompt_tokens"]+counts["completion_tokens"]!=counts["total_tokens"]:
            changed.append("total_mismatch")
        for parent,key,label,base in (("prompt_tokens_details","cached_tokens","cached_tokens","prompt_tokens"),
                                     ("completion_tokens_details","reasoning_tokens","reasoning_tokens","completion_tokens")):
            detail=usage.get(parent)
            if detail is None:unknown.append(parent+"_null" if parent in usage else parent+"_absent")
            elif type(detail) is not dict:changed.append(parent+"_invalid")
            else:
                number(detail,key,label)
                if label in counts and base in counts and counts[label]>counts[base]:changed.append(label+"_exceeds_parent")
    status=1 if changed else 2 if unknown else 0
    return {"qualified":status==0,"exit":status,"changed":changed,"unavailable":unknown,"observed_counts":counts,
            "approved_sha256":pin,"captured_sha256":hashlib.sha256(wire_raw).hexdigest(),
            "billing_verified":False,"account_quota_verified":False}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan",type=Path);p.add_argument("wire",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    def r(path):
        with path.open("rb") as f:return f.read(1024*1024+1)
    try:o=review(r(a.plan),r(a.wire),a.require_plan_sha256)
    except (ValueError,OSError,TypeError,RecursionError):p.exit(2,"usage evidence unavailable\n")
    print(json.dumps(o,sort_keys=True));return o["exit"]
if __name__=="__main__":raise SystemExit(main())
