"""Check approved model-visible history after explicitly failed turns."""
import argparse
import hashlib
import json
from pathlib import Path
def roster(rows):
    if type(rows) is not list or len(rows)>10000:raise ValueError("bounded history")
    ids=set()
    for row in rows:
        if type(row) is not dict or set(row)!={"id","role","kind","text"}:raise ValueError("explicit turn roster")
        if any(type(v) is not str or len(v)>32768 for v in row.values()) or not row["id"] or row["id"] in ids:
            raise ValueError("unique bounded turn identity")
        ids.add(row["id"])
    return rows

def review(before,settled,failed_ids,delivered):
    roster(before);roster(settled);roster(delivered)
    expected=roster(before+settled)
    if type(failed_ids) is not list or len(failed_ids)>10000 or any(type(i) is not str or not i or len(i)>32768 for i in failed_ids) or len(set(failed_ids))!=len(failed_ids):
        raise ValueError("explicit failed IDs")
    failed=set(failed_ids)
    if failed&{r["id"] for r in expected}:raise ValueError("failure overlaps approved history")
    actual={r["id"]:r for r in delivered};wanted={r["id"]:r for r in expected}
    return {"matched":expected==delivered,"missing":[r["id"] for r in expected if r["id"] not in actual],
            "unexpected":[r["id"] for r in delivered if r["id"] not in wanted],
            "changed":[r["id"] for r in expected if r["id"] in actual and r!=actual[r["id"]]],
            "failed_published":[r["id"] for r in delivered if r["id"] in failed],
            "order_match":[r["id"] for r in expected]==[r["id"] for r in delivered]}

def read(path):
    with path.open("rb") as f:data=f.read(4*1024*1024+1)
    if len(data)>4*1024*1024:raise ValueError("file budget")
    return data

def decode(raw):
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:raise ValueError("duplicate JSON key")
            result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=unique)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:
        approved=read(a.approved)
        if hashlib.sha256(approved).hexdigest()!=a.require_approved_sha256:raise ValueError("approval pin")
        plan=decode(approved)
        if type(plan) is not dict or set(plan)!={"before","settled","failed_ids"}:raise ValueError("explicit plan")
        r=review(plan["before"],plan["settled"],plan["failed_ids"],decode(read(a.delivered)))
    except (ValueError,OSError,TypeError,RecursionError):p.exit(2,"Failed turn evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
