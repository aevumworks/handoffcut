"""Replay the saved native traces using only the dependency-free receipt."""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from poll_deadline_receipt import review

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":")).encode()

def check():
    data=json.loads(Path(__file__).with_name("openai-vector-poll-deadline-observed.json").read_bytes())
    seen=set()
    for row in data["rows"]:
        ident=(row["case"],row["kind"],row["path"])
        if ident in seen: raise ValueError("duplicate case")
        seen.add(ident)
        expected_contract={"operation_id":":".join(ident),"timeout_ns":5000000000,
                           "max_attempts":8,"require_remaining_budget":True}
        if row["deadline_contract"]!=expected_contract:raise ValueError("contract differs")
        raw=canonical(expected_contract)
        pin=hashlib.sha256(raw).hexdigest()
        if pin!=row["contract_sha256"]:raise ValueError("pin mismatch")
        result=review(raw,canonical(row["observations"]),pin)
        if result["matched"]!=(row["path"]=="strict"):raise ValueError("unexpected acceptance")
        if result["matched"]!=row["receipt_matched"] or result["violations"]!=row["violations"]:
            raise ValueError("reported verdict differs")
        if result["attempts"]!=row["attempts"] or result["reported_status"]!=row["status"]:
            raise ValueError("reported observation differs")
    expected={(case,kind,path) for case in ("timely","late_response","pending_then_timely",
              "pending_then_late","never_terminal","failed_terminal") for kind in ("file","batch")
              for path in ("sdk_poll","sdk_async_poll","strict")}
    if seen!=expected:raise ValueError("case coverage differs")
    return {"observations_verified":len(seen),"strict_policy_matches":12,"live_requests":0}

if __name__=="__main__":
    print(json.dumps(check(),sort_keys=True))
