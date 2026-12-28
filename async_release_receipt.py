"""Offline qualification of a controlled one-slot aborted-stream release probe.

The receiver log must be obtained from the actual independent loopback
server. This deliberately does not certify connection reuse or general
production HTTP pools.
"""
import argparse
import json
from pathlib import Path

def review(report, required):
    if not isinstance(required,list) or not required or len(required)>128 or any(not isinstance(x,str) or not x for x in required) or len(set(required))!=len(required):
        raise ValueError("invalid independently chosen roster")
    if not isinstance(report,dict) or not isinstance(report.get("results"),list) or len(report["results"])>128:
        raise ValueError("invalid report")
    rows={}
    for row in report["results"]:
        if not isinstance(row,dict) or not isinstance(row.get("mode"),str) or not row["mode"] or row["mode"] in rows:
            raise ValueError("invalid or duplicate mode")
        rows[row["mode"]]=row
    failures=[]
    for name in required:
        row=rows.get(name)
        if row is None:
            failures.append({"mode":name,"reason":"missing"});continue
        # A normal consumer exit or post-GC recovery is not independent proof.
        if row.get("first_socket_disconnected_before_probe") is not True:
            failures.append({"mode":name,"reason":"first_transport_not_released"})
        if row.get("probe_before_gc")!="ok":
            failures.append({"mode":name,"reason":"pre_gc_probe_not_successful"})
        count=row.get("accepted_requests_before_gc")
        if type(count) is not int or count!=2:
            failures.append({"mode":name,"reason":"receiver_admission_not_exact"})
    return {"matched":not failures,"checked":len(required),"failures":failures}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path)
    p.add_argument("modes",nargs="+")
    args=p.parse_args()
    try:
        if args.report.stat().st_size>1<<20:raise ValueError("report budget")
        result=review(json.loads(args.report.read_text(encoding="utf-8-sig")),args.modes)
    except (OSError,ValueError,TypeError):p.exit(2,"Invalid report or roster.\n")
    print(json.dumps(result,sort_keys=True))
    return 0 if result["matched"] else 1
if __name__=="__main__":raise SystemExit(main())
