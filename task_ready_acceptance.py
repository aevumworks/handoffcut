"""Independently verify a delivered read-only task plan against pinned graph and costs."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import re
from task_graph_store import canonical, encode, token, unique, MAX_BYTES


def exact(a,b):
    if type(a) is not type(b): return False
    if isinstance(a,dict):
        return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
    if isinstance(a,list):
        return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
    return a==b


def expected_plan(approved):
    if not isinstance(approved,dict) or set(approved)!={"snapshot","costs"}:
        raise ValueError("approved snapshot and full cost roster required")
    snap=approved["snapshot"];costs=approved["costs"]
    if not isinstance(snap,dict) or set(snap)!={"store_id","revision","sha256","graph"}:
        raise ValueError("snapshot shape")
    if (not isinstance(snap["store_id"],str) or not re.fullmatch("[0-9a-f]{32}",snap["store_id"])
        or type(snap["revision"]) is not int or not 0<=snap["revision"]<2**63
        or hashlib.sha256(encode(snap["graph"]).encode()).hexdigest()!=snap["sha256"]):
        raise ValueError("snapshot identity or graph digest")
    rows=canonical(snap["graph"])
    tasks={r["id"]:r for r in rows}
    if not isinstance(costs,dict) or costs.keys()!=tasks.keys() or any(type(v) is not int or not 0<=v<2**31 for v in costs.values()):
        raise ValueError("invalid complete cost roster")
    consumers={k:[] for k in tasks}
    for k,r in tasks.items():
        for d in r["dependencies"]:consumers[d].append(k)
    ready=[];held=[]
    for k,r in tasks.items():
        waiting=[d for d in r["dependencies"] if tasks[d]["status"]!="closed"]
        if r["status"]!="open" or waiting:
            held.append({"id":k,"status":r["status"],"waiting_for":waiting})
            continue
        # Independent set/BFS traversal, not the optimized producer's bit planes.
        seen={k};queue=deque([k])
        while queue:
            for child in consumers[queue.popleft()]:
                if child not in seen:
                    seen.add(child);queue.append(child)
        active=[j for j in seen if tasks[j]["status"]!="closed"]
        ready.append({"id":k,"priority":sum(costs[j] for j in active),"unfinished_impact_count":len(active)})
    ready.sort(key=lambda r:(-r["priority"],r["id"]))
    return {"status":"snapshot_plan","current":token(snap),"ready":ready,"held":held,
            "ready_count":len(ready),"held_count":len(held)}


def review(approved, delivered):
    expected=expected_plan(approved)
    if not isinstance(delivered,dict):raise ValueError("delivered plan object required")
    categories=[]
    if set(delivered)!=set(expected):categories.append("fields")
    for k,value in expected.items():
        if k not in delivered or not exact(delivered[k],value):categories.append(k)
    return {"accepted":not categories,"differences":categories,
            "expected_ready_count":expected["ready_count"],"expected_held_count":expected["held_count"],
            "snapshot":expected["current"]}


def read_bounded(path):
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("byte budget")
    return raw


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved");p.add_argument("delivered");p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:
        raw=read_bounded(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:raise ValueError("approved bytes differ")
        approved=json.loads(raw,object_pairs_hook=unique)
        delivered=json.loads(read_bounded(a.delivered),object_pairs_hook=unique)
        result=review(approved,delivered)
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(result,sort_keys=True));return int(not result["accepted"])

if __name__=="__main__":raise SystemExit(main())
