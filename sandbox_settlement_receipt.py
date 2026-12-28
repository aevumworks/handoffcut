"""Read-only settlement check, never makes provider calls or deletes resources."""
import argparse
import hashlib
import json
from pathlib import Path

STATES={"running","paused","terminated","unknown"}
MAX_BYTES=1024*1024
def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate key")
        out[k]=v
    return out
def load(path):
    with Path(path).open("rb") as f:b=f.read(MAX_BYTES+1)
    if len(b)>MAX_BYTES:raise ValueError("input budget")
    return b,json.loads(b,object_pairs_hook=unique)
def uid(x):return type(x) is str and 0<len(x)<=256
def review(contract,observation):
    if type(contract) is not dict or set(contract)!={"schema","resource_id","allowed_terminal_states"} or contract["schema"]!="handoffcut.sandbox-settlement.v1" or not uid(contract["resource_id"]):
        raise ValueError("contract")
    allowed=contract["allowed_terminal_states"]
    if type(allowed) is not list or not allowed or any(type(s) is not str or s not in ("paused","terminated") for s in allowed) or len(set(allowed))!=len(allowed):
        raise ValueError("terminal policy")
    if type(observation) is not dict or set(observation)!={"resource_id","state","verified_after_attempt"} or not uid(observation["resource_id"]) or type(observation["state"]) is not str or observation["state"] not in STATES or type(observation["verified_after_attempt"]) is not bool:
        raise ValueError("observation")
    reasons=[]
    if observation["resource_id"]!=contract["resource_id"]:reasons.append("wrong_resource")
    if not observation["verified_after_attempt"] or observation["state"]=="unknown":reasons.append("settlement_unverified")
    elif observation["state"] not in allowed:reasons.append("terminal_state_not_allowed")
    return {"matched":not reasons,"state":observation["state"],"reasons":reasons}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract");p.add_argument("observation");p.add_argument("--require-contract-sha256",required=True);a=p.parse_args()
    try:
        b,c=load(a.contract)
        if hashlib.sha256(b).hexdigest()!=a.require_contract_sha256:raise ValueError("pin")
        _,o=load(a.observation);r=review(c,o)
    except (ValueError,OSError,UnicodeError,RecursionError):p.exit(2,"settlement evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
