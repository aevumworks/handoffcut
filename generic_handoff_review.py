"""Verify an independently approved field roster without importing Pydantic."""
import argparse,hashlib,json,re
from pathlib import Path
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path):
    with Path(path).open("rb") as f:raw=f.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:raise ValueError("input byte budget")
    return raw
def pairs(lst):
    out={}
    for k,v in lst:
        if k in out:raise ValueError("duplicate JSON key")
        out[k]=v
    return out
def nonfinite(_):raise ValueError("nonfinite")
def decode(raw):return json.loads(raw.decode("utf8"),object_pairs_hook=pairs,parse_constant=nonfinite)
def fields(x,want):
    if type(x) is not dict or set(x)!=set(want):raise ValueError("unexpected fields")
def roster(rows):
    if type(rows) is not list or not 1<=len(rows)<=128:raise ValueError("invalid roster")
    out={}
    for r in rows:
        if type(r) is not dict:raise ValueError("invalid row")
        k=r.get("id")
        if type(k) is not str or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}",k) or k in out:raise ValueError("invalid/duplicate ID")
        out[k]=r
    return out
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)
def review(plan_raw,pin,trace_raw):
    if not re.fullmatch(r"[0-9a-f]{64}",pin) or sha(plan_raw)!=pin:raise ValueError("unapproved plan")
    p,t=decode(plan_raw),decode(trace_raw);fields(p,("schema","cases"));fields(t,("schema","plan_sha256","cases"))
    if p["schema"]!="generic-handoff-plan-v1" or t["schema"]!="generic-handoff-trace-v1" or t["plan_sha256"]!=pin:raise ValueError("invalid/stale trace")
    a,b=roster(p["cases"]),roster(t["cases"])
    if set(a)!=set(b):raise ValueError("case roster mismatch")
    rows=[]
    for name,r in sorted(a.items()):
        fields(r,("id","policy","outer","approved"))
        if r["policy"] not in ("ignore","allow","forbid") or r["outer"] not in ("shared","separate","shared_explicit","separate_explicit"):
            raise ValueError("unsupported fixture")
        want=r["approved"];fields(want,("value","label"))
        if type(want["value"]) is not int or type(want["label"]) is not str:raise ValueError("unsupported approved fields")
        q=b[name];fields(q,("id","accepted","same_instance","observed","wire"))
        if type(q["accepted"]) is not bool or type(q["same_instance"]) is not bool:raise ValueError("invalid flags")
        runtime,wire=q["observed"],q["wire"]
        if not q["accepted"] and (runtime is not None or wire is not None or q["same_instance"]):raise ValueError("contradictory rejection evidence")
        if q["accepted"] and type(runtime) is not dict:raise ValueError("runtime fields required")
        if wire is not None and type(wire) is not dict:raise ValueError("wire object or unavailable")
        if runtime is not None and not set(runtime)<=set(want):raise ValueError("runtime observation outside approved fields")
        checks={"accepted":q["accepted"],"runtime":runtime is not None and canonical(runtime)==canonical(want),
                "wire_exact":wire is not None and canonical(wire)==canonical(want),
                "wire_no_extra":wire is not None and set(wire)<=set(want)}
        rows.append({"id":name,"same_instance":q["same_instance"],"checks":checks,"matches":all(checks.values())})
    return {"cases":len(rows),"matches":sum(r["matches"] for r in rows),"rows":rows,"plan_sha256":pin,"trace_sha256":sha(trace_raw)}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan");p.add_argument("trace");p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:r=review(read(a.plan),a.require_plan_sha256,read(a.trace))
    except (ValueError,OSError,TypeError,UnicodeError,RecursionError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(r,sort_keys=True));return int(r["cases"]!=r["matches"])
if __name__=="__main__":raise SystemExit(main())
