"""Read-only priority projection for an explicitly pinned task-graph snapshot."""
import argparse,json,sqlite3
from pathlib import Path
from task_graph_store import snapshot,token,canonical,read
from task_priority_receipt import graph,descendant_masks,weighted

def plan(rows,costs):
    rows=canonical(rows)
    names={r["id"] for r in rows}
    if not isinstance(costs,dict) or set(costs)!=names or any(type(c) is not int or not 0<=c<2**31 for c in costs.values()):
        raise ValueError("complete nonnegative cost roster required")
    states={r["id"]:r["status"] for r in rows}
    tasks=[{"id":r["id"],"cost":costs[r["id"]] if r["status"]!="closed" else 0,
            "dependencies":r["dependencies"]} for r in rows]
    ids,weights,adj,order=graph(tasks)
    masks=descendant_masks(adj,order);scores=weighted(masks,weights,"once")
    unfinished=sum(1<<i for i,k in enumerate(ids) if states[k]!="closed")
    ready=[];held=[]
    for i,r in enumerate(rows):
        k=r["id"];waiting=[d for d in r["dependencies"] if states[d]!="closed"]
        if r["status"]=="open" and not waiting:
            ready.append({"id":k,"priority":scores[i],"unfinished_impact_count":(masks[i]&unfinished).bit_count()})
        else:held.append({"id":k,"status":r["status"],"waiting_for":waiting})
    ready.sort(key=lambda r:(-r["priority"],r["id"]))
    return {"ready":ready,"held":held,"ready_count":len(ready),"held_count":len(held)}

def from_store(path,request):
    if not isinstance(request,dict) or set(request)!={"expected","costs"}:raise ValueError("explicit snapshot token and cost roster required")
    current=snapshot(path);ident=token(current)
    expected=request["expected"]
    if not isinstance(expected,dict) or set(expected)!=set(ident) or type(expected["revision"]) is not int or not isinstance(expected["store_id"],str) or not isinstance(expected["sha256"],str):
        raise ValueError("invalid expected snapshot token")
    if expected!=ident:return {"status":"stale","current":ident}
    return {"status":"snapshot_plan","current":ident,**plan(current["graph"],request["costs"])}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("database",type=Path);p.add_argument("request",type=Path);a=p.parse_args()
    try:result=from_store(a.database,read(a.request))
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,RecursionError) as e:
        print(json.dumps({"status":"unavailable","error_type":type(e).__name__}));return 2
    print(json.dumps(result,sort_keys=True));return int(result["status"]=="stale")
if __name__=="__main__":raise SystemExit(main())
