"""Two distinct priority policies, simulated only on fictional task plans."""
from small_schedule_receipt import graph,review

def plan(ds):
    return dict(tasks=[dict(id=n,duration=d,depends_on=p) for n,d,p in zip("ABCDE",ds,[[],[],["A","B"],["A"],[]])])

def schedule(p,policy):
    ids,d,dep=graph(p);n=len(ids);children=[[] for _ in ids]
    for i,m in enumerate(dep):
        for j in range(n):
            if m>>j&1:children[j].append(i)
    def descend(i):
        return {i}.union(*(descend(j) for j in children[i]))
    def path(i):
        return d[i]+max((path(j) for j in children[i]),default=0)
    score=[sum(d[j] for j in descend(i)) if policy=="unique" else path(i) for i in range(n)]
    running={};done=0;t=0;trace=[]
    while done!=(1<<n)-1:
        for worker,(i,end) in list(running.items()):
            if end==t:
                done|=1<<i;del running[worker]
        busy={i for i,_ in running.values()}
        ready=sorted([i for i,m in enumerate(dep) if not done>>i&1 and i not in busy and m&done==m],key=lambda i:(-score[i],ids[i]))
        for worker,i in zip([w for w in (0,1) if w not in running],ready):
            running[worker]=(i,t+d[i])
            trace.append(dict(id=ids[i],worker=worker,start=t,end=t+d[i]))
        if running:t=min(end for _,end in running.values())
    return trace

if __name__=="__main__":
    import json
    print(json.dumps([dict(durations=ds,policy=policy,trace=schedule(plan(ds),policy),
                           result=review(plan(ds),schedule(plan(ds),policy)))
                      for ds in ([1,3,2,2,4],[1,5,3,2,5])
                      for policy in ("unique","path")],indent=2))
