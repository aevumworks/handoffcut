"""Verify literal ordered context document identities and hashes before reuse."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES=2*1024*1024
MAX_FILES=4096
PATH=re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*)*\Z")

def sha(raw):return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON key")
        out[k]=v
    return out

def reject(_):raise ValueError("non-JSON value")

def roster(raw):
    if type(raw) is not bytes or not 0<len(raw)<=MAX_BYTES:raise ValueError("bounded roster required")
    obj=json.loads(raw,object_pairs_hook=unique,parse_constant=reject)
    if type(obj) is not dict or set(obj)!={"files"} or type(obj["files"]) is not list or len(obj["files"])>MAX_FILES:
        raise ValueError("explicit file roster required")
    out={}
    for f in obj["files"]:
        if type(f) is not dict or set(f)!={"path","sha256"}:
            raise ValueError("explicit document path and hash required")
        path,digest=f["path"],f["sha256"]
        if type(path) is not str or len(path)>512 or not PATH.fullmatch(path) or path in out:
            raise ValueError("invalid or duplicate logical document path")
        if type(digest) is not str or not re.fullmatch("[a-f0-9]{64}",digest):
            raise ValueError("invalid content digest")
        out[path]=digest
    return out

def review(approved,observed,pin):
    if sha(approved)!=pin:raise ValueError("approved roster digest")
    a,b=roster(approved),roster(observed)
    if not a:raise ValueError("empty approved roster")
    missing=sorted(a.keys()-b.keys());extra=sorted(b.keys()-a.keys())
    changed=[k for k in a if k in b and a[k]!=b[k]]
    order=list(a)==list(b)
    membership=not(missing or extra)
    return {"matched":membership and not changed and order,"membership_matched":membership,
            "ordered_paths_matched":order,"content_matched":membership and not changed,
            "missing_paths":missing,"extra_paths":extra,"changed_paths":changed,
            "approved_sha256":pin,"observed_sha256":sha(observed),
            "approved_count":len(a),"observed_count":len(b),"execution_authorized":False}

def read(path):
    with path.open("rb") as f:return f.read(MAX_BYTES+1)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=review(read(a.approved),read(a.observed),a.require_approved_sha256)
    except (ValueError,OSError,UnicodeError,RecursionError):p.exit(2,"context roster evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])

if __name__=="__main__":raise SystemExit(main())
