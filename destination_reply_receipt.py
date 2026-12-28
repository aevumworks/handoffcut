"""Read-only verification of independently observed final replies to exact targets."""
import argparse
import hashlib
import json
from pathlib import Path
from poll_deadline_receipt import bounded,read

def text_field(x):return type(x) is str and 0<len(x)<=256
def review(contract_raw,observed_raw,pin):
    if hashlib.sha256(contract_raw).hexdigest()!=pin:raise ValueError("contract pin")
    c=bounded(contract_raw);o=bounded(observed_raw)
    if not isinstance(c,dict) or set(c)!={"run_id","targets"} or not text_field(c["run_id"]) or not isinstance(c["targets"],list) or not 1<=len(c["targets"])<=4096:
        raise ValueError("contract shape")
    targets=c["targets"]
    if any(not text_field(x) for x in targets) or len(set(targets))!=len(targets):raise ValueError("target identity")
    if not isinstance(o,dict) or set(o)!={"run_id","complete","deliveries"} or o["run_id"]!=c["run_id"] or type(o["complete"]) is not bool or type(o["deliveries"]) is not list or len(o["deliveries"])>32768:
        raise ValueError("observation shape or run mismatch")
    delivered=set();seen=set();other=0;acks=0
    for d in o["deliveries"]:
        if not isinstance(d,dict) or set(d)!={"id","target","kind"} or any(not text_field(x) for x in d.values()) or d["kind"] not in ("final","acknowledgment"):
            raise ValueError("delivery shape")
        if d["id"] in seen:raise ValueError("duplicate delivery identity")
        seen.add(d["id"])
        if d["kind"]=="acknowledgment":acks+=1
        elif d["target"] not in targets:other+=1
        else:delivered.add(d["target"])
    missing=[t for t in targets if t not in delivered]
    status="matched" if not missing and o["complete"] else "unverified" if not o["complete"] else "differs"
    return {"status":status,"targets":len(targets),"matched_targets":len(delivered),"missing_target_ordinals":[i for i,t in enumerate(targets) if t in missing],
            "other_final_deliveries":other,"acknowledgments":acks}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract",type=Path);p.add_argument("observation",type=Path);p.add_argument("--require-contract-sha256",required=True);a=p.parse_args()
    try:r=review(read(a.contract),read(a.observation),a.require_contract_sha256)
    except (OSError,ValueError,TypeError,RecursionError):p.exit(2,"Reply evidence unavailable.\n")
    print(json.dumps(r,sort_keys=True))
    return {"matched":0,"differs":1,"unverified":2}[r["status"]]
if __name__=="__main__":raise SystemExit(main())
