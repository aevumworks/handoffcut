"""Exact small two-worker precedence schedule receipt; no task execution."""
import argparse
import functools
import hashlib
import itertools
import json
from pathlib import Path

MAX_TASKS=8
MAX_DURATION=16
MAX_FILE=64*1024


def graph(plan):
    if type(plan) is not dict or set(plan)!={"tasks"} or type(plan["tasks"]) is not list or not 1<=len(plan["tasks"])<=MAX_TASKS:
        raise ValueError("bounded task roster")
    tasks=plan["tasks"];ids=[];duration=[];deps=[]
    for row in tasks:
        if type(row) is not dict or set(row)!={"id","duration","depends_on"}:
            raise ValueError("task fields")
        name,d,p=row["id"],row["duration"],row["depends_on"]
        if (type(name) is not str or not name or len(name)>64 or name in ids or
            type(d) is not int or not 1<=d<=MAX_DURATION or type(p) is not list or
            any(type(x) is not str for x in p) or len(set(p))!=len(p)):
            raise ValueError("task profile")
        ids.append(name);duration.append(d);deps.append(p)
    index={name:i for i,name in enumerate(ids)}
    masks=[]
    for p in deps:
        if any(x not in index for x in p):
            raise ValueError("dependency identity")
        masks.append(sum(1<<index[x] for x in p))
    seen=0
    while True:
        nxt=seen
        for i,m in enumerate(masks):
            if m&seen==m:
                nxt|=1<<i
        if nxt==seen:break
        seen=nxt
    if seen!=(1<<len(ids))-1:
        raise ValueError("cyclic graph")
    return ids,tuple(duration),tuple(masks)


def optimum(duration,deps, *, witness=False):
    """Exact event-state DP, including deliberate idle choices.

    With all roots ready at time zero, fixed positive durations, identical
    workers, no resource constraints beyond capacity, a left-shifted optimum
    exists with starts at zero or a completion event.
    """
    full=(1<<len(duration))-1
    choices={}
    @functools.lru_cache(maxsize=None)
    def visit(done,running):
        if done==full:return 0
        busy=sum(1<<i for i,_ in running)
        ready=[i for i,m in enumerate(deps) if not (done|busy)&(1<<i) and m&done==m]
        free=2-len(running)
        best=sum(duration)+1
        for count in range(min(len(ready),free)+1):
            for start in itertools.combinations(ready,count):
                live=running+tuple((i,duration[i]) for i in start)
                if not live:continue
                delta=min(r for _,r in live)
                now=done
                for i,r in live:
                    if r==delta:now|=1<<i
                after=tuple(sorted((i,r-delta) for i,r in live if r>delta))
                cost=delta+visit(now,after)
                if cost<best:
                    best=cost
                    if witness:choices[done,running]=(start,delta,now,after)
        return best
    result=visit(0,())
    states=visit.cache_info().currsize
    if not witness:return result,states
    trace=[];done=0;running=();workers={};time=0
    while done!=full:
        start,delta,now,after=choices[done,running]
        free=iter(w for w in (0,1) if w not in workers.values())
        for i in start:
            worker=next(free);workers[i]=worker
            trace.append((i,worker,time,time+duration[i]))
        workers={i:workers[i] for i,_ in after}
        done,running=now,after
        time+=delta
    assert time==result
    return result,states,trace


def review(plan,trace):
    ids,duration,deps=graph(plan)
    index={name:i for i,name in enumerate(ids)}
    if type(trace) is not list or len(trace)!=len(ids):
        raise ValueError("trace roster")
    rows={}
    for entry in trace:
        if type(entry) is not dict or set(entry)!={"id","worker","start","end"}:
            raise ValueError("trace fields")
        i=entry["id"];worker=entry["worker"];start=entry["start"];end=entry["end"]
        if (type(i) is not str or i not in index or i in rows or type(worker) is not int or worker not in (0,1) or
                type(start) is not int or type(end) is not int or start<0 or end>1024):
            raise ValueError("trace evidence")
        rows[i]=(worker,start,end)
    faults=[]
    for i,name in enumerate(ids):
        worker,start,end=rows[name]
        if end-start!=duration[i]:faults.append("duration")
        for j,p in enumerate(ids):
            if deps[i]&(1<<j) and rows[p][2]>start:faults.append("precedence")
    for worker in (0,1):
        intervals=sorted((s,e) for w,s,e in rows.values() if w==worker)
        if any(e>next_s for (_,e),(next_s,_) in zip(intervals,intervals[1:])):
            faults.append("overlap")
    best,states=optimum(duration,deps)
    makespan=max(e for _,_,e in rows.values())
    return dict(feasible=not faults,optimal=not faults and makespan==best,
                makespan=makespan,optimum=best,gap=makespan-best if not faults else None,
                faults=sorted(set(faults)),states=states)


def read(path):
    with Path(path).open("rb") as f:
        raw=f.read(MAX_FILE+1)
    if len(raw)>MAX_FILE:raise ValueError("input budget")
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError("duplicate field")
            d[k]=v
        return d
    return raw,json.loads(raw,object_pairs_hook=unique)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan");p.add_argument("trace");p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        raw,plan=read(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("plan pin")
        _,trace=read(a.trace)
        r=review(plan,trace)
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        print(json.dumps({"feasible":False,"optimal":False,"error":"invalid evidence"}));return 2
    print(json.dumps(r,sort_keys=True));return int(not r["optimal"])


if __name__=="__main__":
    raise SystemExit(main())
