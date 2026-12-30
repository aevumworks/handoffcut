"""Verify a settled standalone SQLite turn export against approved row digests."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import stat
import tempfile

LIMIT=32*1024*1024
MAX_ROWS=4096


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_plan(raw,pin):
    if sha(raw)!=pin or not 1<=len(raw)<=1024*1024:raise ValueError("approved plan pin")
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate member")
            out[k]=v
        return out
    rows=json.loads(raw.decode("utf8"),object_pairs_hook=unique)
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_ROWS:raise ValueError("bounded plan")
    result={}
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"id","body_sha256"}:raise ValueError("row declaration")
        k,h=row["id"],row["body_sha256"]
        if type(k) is not int or not 1<=k<=2**63-1 or k in result or not isinstance(h,str) or not re.fullmatch("[0-9a-f]{64}",h):
            raise ValueError("row identity")
        result[k]=h
    return result


def snapshot(path):
    path=Path(path)
    if not stat.S_ISREG(path.lstat().st_mode):raise ValueError("ordinary snapshot required")
    # Only settled explicitly exported standalone files, never a live DB.
    def sidecars():
        return any(Path(str(path)+s).exists() for s in ("-wal","-shm","-journal"))
    if sidecars():raise ValueError("standalone file required; sidecar present")
    before=path.stat()
    with path.open("rb") as f:raw=f.read(LIMIT+1)
    after=path.stat()
    if not 1<=len(raw)<=LIMIT or len(raw)!=before.st_size or (before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_size,after.st_mtime_ns,after.st_ctime_ns) or sidecars():
        raise ValueError("settled bounded snapshot required")
    return raw


def review(plan_raw,pin,path):
    expected=load_plan(plan_raw,pin)
    raw=snapshot(path)
    with tempfile.TemporaryDirectory(prefix="turn-snapshot-review-") as t:
        local=Path(t)/"received.sqlite";local.write_bytes(raw)
        con=sqlite3.connect(local.as_uri()+"?mode=ro&immutable=1",uri=True)
        try:
            # Only a fixed illustrative export table, not arbitrary SQL.
            if con.execute("PRAGMA quick_check(1)").fetchall()!=[("ok",)]:raise ValueError("SQLite quick_check failed")
            info=con.execute("PRAGMA table_info(turns)").fetchall()
            if [(x[1],x[2].upper(),x[5]) for x in info]!=[("id","INTEGER",1),("body","TEXT",0)]:
                raise ValueError("unsupported export table")
            rows=con.execute("SELECT id,body FROM turns ORDER BY id LIMIT ?",(MAX_ROWS+1,)).fetchall()
            if len(rows)>MAX_ROWS:raise ValueError("row budget")
            observed={}
            for k,v in rows:
                if type(k) is not int or k<1 or not isinstance(v,str) or len(v)>65536:raise ValueError("unsupported row")
                observed[k]=sha(v.encode("utf8"))
        finally:con.close()
    missing=sorted(expected.keys()-observed.keys());extra=sorted(observed.keys()-expected.keys())
    changed=sorted(k for k in expected.keys()&observed.keys() if expected[k]!=observed[k])
    return {"scope":"standalone_turn_export_rows","matched":not(missing or extra or changed),
            "quick_check_ok":True,"approved_plan_sha256":pin,"snapshot_sha256":sha(raw),
            "missing_ids":missing,"extra_ids":extra,"changed_ids":changed,"observed_rows":len(observed)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("snapshot",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f:raw=f.read(1024*1024+1)
        r=review(raw,a.require_plan_sha256,a.snapshot)
    except (OSError,ValueError,TypeError,RecursionError,sqlite3.Error):
        p.exit(2,"turn snapshot evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])


if __name__=="__main__":raise SystemExit(main())
