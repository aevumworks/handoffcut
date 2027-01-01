import concurrent.futures,json,os,subprocess,sys
from fractions import Fraction
from local_cpu_budget import assess
def main():
    original=sorted(os.sched_getaffinity(0));rows=[]
    for n in [i for i in (1,2,4,8) if i<=len(original)]:
        code="import os,json,concurrent.futures; p=concurrent.futures.ProcessPoolExecutor();print(json.dumps({'logical':os.cpu_count(),'affinity':sorted(os.sched_getaffinity(0)),'python_processpool_default':p._max_workers}));p.shutdown()"
        raw=subprocess.check_output(["taskset","-c",",".join(map(str,original[:n])),sys.executable,"-c",code],text=True)
        x=json.loads(raw);r=assess(x["logical"],x["affinity"]);assert r["affinity_cpus"]==n
        rows.append({"actual_child":x,"assessment":r})
    controls=[]
    for chain in (None,["max 100000"],["150000 100000"],["400000 100000","150000 100000"],["50000 100000"]):
        r=assess(192,list(range(8)),chain)
        controls.append({"chain":chain,"upper_bound":r["visible_nominal_cpu_equivalent_cap"],"starting_hint":r["cpu_bound_worker_starting_hint"],"known":r["quota_entries_supplied"]})
    assert [x["upper_bound"] for x in controls]==["8","8","3/2","3/2","1/2"]
    print(json.dumps({"python":sys.version.split()[0],"actual":rows,"synthetic_quota_controls":controls},indent=2))
if __name__=="__main__":main()
