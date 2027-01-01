"""Read-only Linux calling-thread affinity and supplied CPU quota evidence."""
import argparse,json,os
from fractions import Fraction
from pathlib import Path

def parse_cpu_max(value):
    if not isinstance(value,str) or len(value)>128 or not value.isascii():
        raise ValueError("invalid cpu.max text")
    parts=value.split()
    if len(parts)!=2 or not parts[1].isdigit() or int(parts[1])<=0:
        raise ValueError("invalid cgroup v2 cpu.max")
    if parts[0]=="max":return None
    if not parts[0].isdigit() or int(parts[0])<=0:raise ValueError("invalid CPU quota")
    return Fraction(int(parts[0]),int(parts[1]))

def assess(logical,affinity,quota_chain=None):
    if type(logical) is not int or logical<=0:
        raise ValueError("invalid logical CPU observation")
    if not isinstance(affinity,list) or not affinity or any(type(i) is not int or i<0 for i in affinity) or len(set(affinity))!=len(affinity):
        raise ValueError("invalid affinity evidence")
    if quota_chain is not None and (not isinstance(quota_chain,list) or not quota_chain):
        raise ValueError("explicit quota chain or unknown required")
    quotas=[] if quota_chain is None else [parse_cpu_max(q) for q in quota_chain]
    finite=[q for q in quotas if q is not None]
    cap=min([Fraction(len(affinity)),*finite])
    return {"reported_logical_cpus":logical,"affinity_cpus":len(affinity),
            "affinity_ids":sorted(affinity),
            "quota_entries":quota_chain,"quota_entries_supplied":quota_chain is not None,
            "finite_quota_cpu_equivalent":str(min(finite)) if finite else None,
            "visible_nominal_cpu_equivalent_cap":str(cap),
            "cpu_bound_worker_starting_hint":max(1,-(-cap.numerator//cap.denominator)),
            "scope":"calling-thread affinity plus caller-supplied quota entries; completeness unverified; not reserved capacity or throughput"}

def read_quota(path):
    with Path(path).open("rb") as f: raw=f.read(129)
    if len(raw)>128:raise ValueError("cpu.max exceeds evidence bound")
    return raw.decode("ascii")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cpu-max",type=Path,action="append",default=None,
      help="caller-supplied cpu.max files for relevant cgroup ancestors; completeness is not verified")
    a=p.parse_args()
    try:
        result=assess(os.cpu_count(),sorted(os.sched_getaffinity(0)),
                      [read_quota(x) for x in a.cpu_max] if a.cpu_max else None)
    except (AttributeError,ValueError,TypeError,OSError,UnicodeError) as e:p.error(str(e))
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
