"""Compare a serialized branch operation with independent parent/prefix intent."""
import hashlib
import json
from poll_deadline_receipt import bounded,read


def digest(items):
    return hashlib.sha256(json.dumps(items,ensure_ascii=True,sort_keys=True,
        separators=(",",":"),allow_nan=False).encode()).hexdigest()


def expected(parent,child,turn,items):
    if not isinstance(parent,str) or not parent or not isinstance(child,str) or not child or child==parent:
        raise ValueError("distinct named branches required")
    if type(turn) is not int or turn<1 or not isinstance(items,list) or len(items)>10000:
        raise ValueError("invalid source history or turn")
    positions=[]
    for i,item in enumerate(items):
        if not isinstance(item,dict):
            raise ValueError("invalid item")
        if item.get("role")=="user":positions.append(i)
    if turn>len(positions):raise ValueError("source turn unavailable")
    cut=positions[turn-1]
    return {"parent":parent,"child":child,"turn":turn,"source_sha256":digest(items),
            "prefix_sha256":digest(items[:cut]),"prefix_items":cut,
            "target_sha256":digest(items[cut])}


def assess(contract,observation):
    if not isinstance(contract,dict) or set(contract)!={"parent","child","turn","source_sha256","prefix_sha256","prefix_items","target_sha256"}:
        raise ValueError("invalid contract")
    for key in ("parent","child"):
        if not isinstance(contract[key],str) or not contract[key]:raise ValueError("invalid branch")
    if contract["parent"]==contract["child"] or type(contract["turn"]) is not int or contract["turn"]<1 or type(contract["prefix_items"]) is not int or contract["prefix_items"]<0:
        raise ValueError("invalid turn")
    for key in ("source_sha256","prefix_sha256","target_sha256"):
        value=contract[key]
        if not isinstance(value,str) or len(value)!=64 or any(c not in "0123456789abcdef" for c in value):raise ValueError("invalid digest")
    if (not isinstance(observation,dict)
            or set(observation)!={"parent_before","source_before","requested_turn","child_after","child_items","source_after","returned"}
            or type(observation["returned"]) is not bool
            or not isinstance(observation["parent_before"],str)
            or type(observation["requested_turn"]) is not int
            or not all(isinstance(observation[k],list) and len(observation[k])<=10000
                       for k in ("source_before","child_items","source_after"))):
        raise ValueError("invalid branch observation")
    reasons=[]
    if observation["parent_before"]!=contract["parent"]:reasons.append("wrong_parent")
    if observation["requested_turn"]!=contract["turn"]:reasons.append("wrong_turn")
    if digest(observation["source_before"])!=contract["source_sha256"]:reasons.append("source_differs")
    if not observation["returned"]:reasons.append("not_returned")
    if observation["child_after"]!=contract["child"]:reasons.append("wrong_child")
    if len(observation["child_items"])!=contract["prefix_items"] or digest(observation["child_items"])!=contract["prefix_sha256"]:reasons.append("prefix_differs")
    if digest(observation["source_after"])!=contract["source_sha256"]:reasons.append("source_not_preserved")
    # Independently bind the selected target in the actual source, not just count.
    try:
        actual=expected(observation["parent_before"],contract["child"],observation["requested_turn"],observation["source_before"])
        if actual["target_sha256"]!=contract["target_sha256"]:reasons.append("target_differs")
    except ValueError:reasons.append("target_unavailable")
    return {"matched":not reasons,"reasons":reasons,"observed_prefix_count":len(observation["child_items"])}


def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract",type=Path);p.add_argument("observation",type=Path)
    p.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args()
    try:
        raw=read(a.contract)
        if hashlib.sha256(raw).hexdigest()!=a.require_contract_sha256:raise ValueError("wrong pin")
        result=assess(bounded(raw),bounded(read(a.observation)))
    except (OSError,ValueError,TypeError,RecursionError):
        p.exit(2,"Invalid or unpinned branch receipt.\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":raise SystemExit(main())
