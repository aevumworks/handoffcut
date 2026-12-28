"""Conservative per-input continuation plan; no uploads or deletion performed."""
from collections import Counter


def plan(roster, events, *, complete):
    """Events are independently observed, ordered admissions/results.

    Only explicitly unadmitted inputs in a complete observation can be
    retried without reconciliation. A returned file ID is not proof of batch
    membership, indexing, payload identity or rollback.
    """
    if type(complete) is not bool or not isinstance(roster,list) or not roster or len(roster)>10000:
        raise ValueError("invalid roster")
    if any(not isinstance(x,str) or not x for x in roster) or len(set(roster))!=len(roster):
        raise ValueError("ambiguous roster")
    state={x:"not_started" for x in roster}; ids={}
    if not isinstance(events,list) or len(events)>30000:
        raise ValueError("event budget")
    for e in events:
        if not isinstance(e,dict) or set(e) not in ({"input","event"},{"input","event","file_id"}):
            raise ValueError("invalid event")
        x=e["input"]; action=e["event"]
        if not isinstance(x,str) or not isinstance(action,str) or x not in state:
            raise ValueError("unknown input")
        if action=="start" and state[x]=="not_started" and set(e)=={"input","event"}:
            state[x]="pending"
        elif action=="accepted" and state[x]=="pending" and set(e)=={"input","event","file_id"}:
            f=e["file_id"]
            if not isinstance(f,str) or not f:
                raise ValueError("invalid object ID")
            state[x]="accepted";ids[x]=f
        elif action in ("error","cancelled") and state[x]=="pending" and set(e)=={"input","event"}:
            state[x]="uncertain"
        else:
            raise ValueError("duplicate or out-of-order event")
    count=Counter(ids.values())
    # Multiple inputs claiming one returned ID require reconciliation unless a
    # separate, explicit deduplication contract exists (not supported here).
    return {"reuse_candidates":{x:ids[x] for x in roster if x in ids and count[ids[x]]==1 and complete},
            "unadmitted_in_observed_operation":[x for x in roster if state[x]=="not_started" and complete],
            "reconcile":[x for x in roster if not complete or state[x] in ("pending","uncertain") or (x in ids and count[ids[x]]!=1)]}


def review(contract_raw, observation_raw, pin):
    import hashlib
    from poll_deadline_receipt import bounded
    if hashlib.sha256(contract_raw).hexdigest()!=pin:
        raise ValueError("approved contract pin mismatch")
    c=bounded(contract_raw); o=bounded(observation_raw)
    if not isinstance(c,dict) or set(c)!={"operation_id","inputs"} or not isinstance(c["operation_id"],str) or not c["operation_id"]:
        raise ValueError("invalid operation contract")
    if not isinstance(o,dict) or set(o)!={"operation_id","complete","events"} or o["operation_id"]!=c["operation_id"]:
        raise ValueError("observation operation mismatch")
    return plan(c["inputs"],o["events"],complete=o["complete"])


def main():
    import argparse
    import json
    from pathlib import Path
    from poll_deadline_receipt import read
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract",type=Path)
    p.add_argument("observation",type=Path)
    p.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args()
    try:
        r=review(read(a.contract),read(a.observation),a.require_contract_sha256)
    except (OSError,ValueError,TypeError,RecursionError):
        p.exit(2,"Invalid or unpinned operation evidence.\n")
    print(json.dumps(r,sort_keys=True))
    # Uncertainty requires reconciliation, never a blanket replay.
    return int(bool(r["reconcile"]))


if __name__=="__main__":
    raise SystemExit(main())
