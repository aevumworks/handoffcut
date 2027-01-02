"""Produce a verified synthetic optimal trace for an independently pinned plan."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

# -I excludes the script directory: keep imports bound to this local source.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from small_schedule_receipt import graph, optimum, read, review


def generate(plan):
    ids,durations,deps=graph(plan)
    best,_,rows=optimum(durations,deps,witness=True)
    trace=[dict(id=ids[i],worker=w,start=s,end=e) for i,w,s,e in rows]
    receipt=review(plan,trace)
    if not receipt["optimal"] or receipt["makespan"]!=best:
        raise ValueError("internal witness disagreement")
    return trace


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan");p.add_argument("output");p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    tmp=None
    try:
        raw,plan=read(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("plan pin")
        trace=generate(plan)
        out=Path(a.output)
        with tempfile.NamedTemporaryFile(mode="wb",dir=out.parent,delete=False) as f:
            tmp=Path(f.name)
            f.write((json.dumps(trace,ensure_ascii=True,sort_keys=True,indent=2)+"\n").encode("ascii"))
            f.flush();os.fsync(f.fileno())
        if not review(plan,read(tmp)[1])["optimal"]:raise ValueError("staged trace")
        if read(a.plan)[0]!=raw:raise ValueError("changed plan")
        os.link(tmp,out)  # exclusive publication; existing output stays intact
        print(json.dumps({"published":True,"makespan":max(r["end"] for r in trace)}))
        return 0
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        print(json.dumps({"published":False,"error":"invalid evidence or unavailable output"}))
        return 2
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)


if __name__=="__main__":
    raise SystemExit(main())
