"""Review captured upload attempt prefixes against a separately pinned local file."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MAX_FILE=512*1024*1024

def prefix_hashes(path,lengths):
    path=Path(path)
    if path.is_symlink() or not path.is_file():raise ValueError("regular source")
    size=path.stat().st_size
    if size>MAX_FILE or any(type(n) is not int or not 0<=n<=size for n in lengths):
        raise ValueError("source or prefix size")
    digest=hashlib.sha256();out={};position=0
    with path.open("rb") as f:
        for n in sorted(set(lengths)|{size}):
            while position<n:
                b=f.read(min(1024*1024,n-position))
                if not b:raise ValueError("source truncated")
                digest.update(b);position+=len(b)
            out[n]=digest.hexdigest()
        if f.read(1):raise ValueError("source extended")
    return size,out

def review(path,attempts,approved):
    if type(attempts) is not list or not 1<=len(attempts)<=100:
        raise ValueError("attempt roster")
    for row in attempts:
        if (type(row) is not dict or set(row)!={"length","complete","sha256"} or
            type(row["complete"]) is not bool or type(row["sha256"]) is not str or
            not re.fullmatch("[0-9a-f]{64}",row["sha256"])):
            raise ValueError("attempt profile")
    size,hashes=prefix_hashes(path,[r["length"] for r in attempts])
    if hashes[size]!=approved:raise ValueError("source pin")
    wrong=[]
    for i,r in enumerate(attempts):
        if r["sha256"]!=hashes[r["length"]] or (r["complete"] and r["length"]!=size):
            wrong.append(i+1)
    full=sum(r["complete"] and r["length"]==size for r in attempts)
    last=attempts[-1]["complete"] and attempts[-1]["length"]==size
    return dict(accepted=not wrong and last,wrong_attempts=wrong,complete_transmissions=full,
                last_complete=last,remote_effect_known=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source");p.add_argument("attempts");p.add_argument("--source-sha256",required=True)
    a=p.parse_args()
    try:
        with Path(a.attempts).open("rb") as f:raw=f.read(65537)
        if len(raw)>65536:raise ValueError("trace budget")
        def unique(pairs):
            d={}
            for k,v in pairs:
                if k in d:raise ValueError("duplicate key")
                d[k]=v
            return d
        result=review(a.source,json.loads(raw,object_pairs_hook=unique),a.source_sha256)
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        print(json.dumps({"accepted":False,"error":"invalid evidence"}));return 2
    print(json.dumps(result,sort_keys=True));return int(not result["accepted"])

if __name__=="__main__":raise SystemExit(main())
