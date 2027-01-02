"""Exact weighted descendant priorities for explicit finite task DAGs."""
import argparse,json,collections
from pathlib import Path

def graph(tasks):
    if not isinstance(tasks,list) or not 1<=len(tasks)<=4096:raise ValueError("bounded task roster required")
    ids=[];index={};costs=[]
    for r in tasks:
        if not isinstance(r,dict) or set(r)!={"id","cost","dependencies"}:raise ValueError("task shape")
        k=r["id"];c=r["cost"]
        if not isinstance(k,str) or not 1<=len(k)<=128 or k in index or type(c) is not int or not 0<=c<=2**31-1:
            raise ValueError("unique IDs and nonnegative integer costs required")
        index[k]=len(ids);ids.append(k);costs.append(c)
    dependents=[[] for _ in ids];indegree=[0]*len(ids);edges=0
    for i,r in enumerate(tasks):
        deps=r["dependencies"]
        if not isinstance(deps,list) or any(not isinstance(d,str) or d not in index for d in deps):raise ValueError("unknown dependency")
        edges+=len(deps)
        if edges>65536:raise ValueError("edge budget")
        for d in set(deps):
            dependents[index[d]].append(i);indegree[i]+=1
    q=collections.deque(i for i,n in enumerate(indegree) if n==0);order=[]
    while q:
        i=q.popleft();order.append(i)
        for j in dependents[i]:
            indegree[j]-=1
            if indegree[j]==0:q.append(j)
    if len(order)!=len(ids):raise ValueError("cycle in task graph")
    return ids,costs,dependents,order

def descendant_masks(dependents,order):
    masks=[0]*len(order)
    for i in reversed(order):
        m=1<<i
        for j in dependents[i]:m|=masks[j]
        masks[i]=m
    return masks

def weight_planes(costs):
    planes=[0]*max(costs,default=0).bit_length()
    for i,c in enumerate(costs):
        while c:
            bit=c&-c;planes[bit.bit_length()-1]|=1<<i;c-=bit
    return planes

def weighted(masks,costs,policy="once"):
    if policy not in ("once","self_extra"):raise ValueError("explicit self-cost policy required")
    planes=weight_planes(costs)
    return [sum((m&p).bit_count()<<k for k,p in enumerate(planes))+(costs[i] if policy=="self_extra" else 0)
            for i,m in enumerate(masks)]

def compute(tasks,policy="once"):
    ids,costs,adj,order=graph(tasks);masks=descendant_masks(adj,order)
    scores=weighted(masks,costs,policy)
    return [{"id":key,"priority":scores[i],"reachable_count":masks[i].bit_count()} for i,key in enumerate(ids)]

def review(tasks,policy="once",observed=None):
    expected=compute(tasks,policy)
    if observed is None:return {"policy":policy,"priorities":expected}
    if not isinstance(observed,list):raise ValueError("observed roster required")
    got={}
    for row in observed:
        if not isinstance(row,dict) or set(row)!={"id","priority"} or not isinstance(row["id"],str) or row["id"] in got or type(row["priority"]) is not int:
            raise ValueError("unique observed task ID and integer priority required")
        got[row["id"]]=row["priority"]
    want={r["id"]:r["priority"] for r in expected}
    missing=sorted(want.keys()-got.keys());extra=sorted(got.keys()-want.keys())
    wrong=sorted(k for k in want.keys()&got.keys() if want[k]!=got[k])
    return {"matches":not(missing or extra or wrong),"missing":missing,"unexpected":extra,"wrong_priorities":wrong,"policy":policy,"priorities":expected}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("input",type=Path);a=p.parse_args()
    try:
        d=json.loads(a.input.read_text(encoding="utf8"))
        if not isinstance(d,dict):raise ValueError("object required")
        r=review(**d);print(json.dumps(r,indent=2));return int(not r.get("matches",True))
    except (OSError,ValueError,TypeError,KeyError) as e:print(json.dumps({"error":str(e)}));return 2
if __name__=="__main__":raise SystemExit(main())
