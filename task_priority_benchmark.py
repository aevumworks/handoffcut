"""Independent reachability and weight-plane experiment; no actual scheduling."""
import hashlib,json,random,statistics,sys,time
from task_priority_receipt import graph,descendant_masks,weighted,compute

def literal(tasks,policy):
    ids,costs,adj,order=graph(tasks);ret=[]
    for i,k in enumerate(ids):
        todo=[i];seen=set()
        while todo:
            j=todo.pop()
            if j not in seen:seen.add(j);todo.extend(adj[j])
        ret.append({"id":k,"priority":sum(costs[j] for j in seen)+(costs[i] if policy=="self_extra" else 0),"reachable_count":len(seen)})
    return ret

def enumerate_bits(masks,costs,policy):
    out=[]
    for i,m in enumerate(masks):
        s=costs[i] if policy=="self_extra" else 0
        while m:
            b=m&-m;s+=costs[b.bit_length()-1];m-=b
        out.append(s)
    return out

def fixtures(n,seed,wide=False):
    rng=random.Random(seed);tasks=[]
    for i in range(n):
        deps=[f"t{rng.randrange(i):04d}" for _ in range(min(i,6))] if i else []
        c=rng.randrange(2**30) if wide else rng.randrange(512)
        tasks.append({"id":f"t{i:04d}","cost":c,"dependencies":deps})
    rng.shuffle(tasks);return tasks

def checksum(data):return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def replay(timing=False):
    rows=[]
    for n in (1,8,32,128,512,1500,3000):
      for wide in (False,True):
        tasks=fixtures(n,2027+n,wide)
        ids,costs,adj,order=graph(tasks);masks=descendant_masks(adj,order)
        for policy in ("once","self_extra"):
            out=compute(tasks,policy);ref=literal(tasks,policy)
            assert out==ref and [r["priority"] for r in out]==enumerate_bits(masks,costs,policy)
            rows.append({"nodes":n,"wide_costs":wide,"policy":policy,"matches":True,"sha256":checksum(out)})
        if timing and n>=512:
            stats={}
            for label,fn in [("enumerated",enumerate_bits),("bit_planes",weighted)]:
                fn(masks,costs,"once");samples=[]
                for _ in range(3):
                    t=time.perf_counter();fn(masks,costs,"once");samples.append((time.perf_counter()-t)*1000)
                stats[label]=statistics.median(samples)
            print(json.dumps({"nodes":n,"wide_costs":wide,"median_ms":stats,"ratio":stats["enumerated"]/stats["bit_planes"]}),file=sys.stderr)
    return {"rows":rows,"total_nodes_per_policy":sum(n*2 for n in (1,8,32,128,512,1500,3000))}
if __name__=="__main__":print(json.dumps(replay("--timing" in sys.argv),indent=2))
