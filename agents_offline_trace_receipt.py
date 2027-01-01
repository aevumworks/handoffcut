"""Review explicit local scripted-model tracing smoke-test observations."""
import argparse
import json
from pathlib import Path
from itertools import product

def roster():
    return list(product(("sync","async","stream"),("run","env","setter"),("no","yes")))

def review(rows):
    if type(rows) is not list or len(rows)!=18:raise ValueError("explicit complete fixture roster required")
    results={}
    for r in rows:
        if type(r) is not dict:raise ValueError("fixture row")
        key=tuple(r.get(k) for k in ("mode","mechanism","proxy"))
        if key not in roster() or key in results:raise ValueError("missing or duplicate fixture")
        for k in ("model_calls","network_attempts","exporter_initializations"):
            if type(r.get(k)) is not int or not 0<=r[k]<=1000:raise ValueError("bounded nonnegative counters")
        if r.get("status") not in ("pass","failure","wrong_output"):raise ValueError("unknown status")
        results[key]=r
    completion=[];transport=[];network=[]
    for key in roster():
        r=results[key];label="/".join(key)
        if r["status"]!="pass" or r["model_calls"]!=1:completion.append(label)
        if r["exporter_initializations"]:transport.append(label)
        if r["network_attempts"]:network.append(label)
    return {"completed_once":not completion,"no_network_attempts":not network,"no_unused_exporter_init":not transport,
            "completion_mismatches":completion,"exporter_init_cases":transport,"network_attempt_cases":network,
            "matched":not(completion or transport or network)}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("observations",type=Path);a=p.parse_args()
    try:
        with a.observations.open("rb") as f:raw=f.read(1024*1024+1)
        if len(raw)>1024*1024:raise ValueError("file budget")
        r=review(json.loads(raw))
    except (ValueError,OSError,TypeError):p.exit(2,"Local trace evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
