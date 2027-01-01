"""Compare deterministic emitted JavaScript against an independently approved clean build."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat

MAX_BYTES=16*1024*1024
MAX_FILES=4096
MAX_ENTRIES=16384
MAX_TOTAL=128*1024*1024


def regular(path):
    if path.is_symlink() or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("ordinary file required")
    with path.open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("file budget")
    return hashlib.sha256(raw).hexdigest(),len(raw)


def snapshot(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError("ordinary build directory required")
    found={}
    entries=0
    total=0
    def visit(directory):
        nonlocal entries,total
        for path in directory.iterdir():
            entries+=1
            if entries>MAX_ENTRIES:raise ValueError("entry budget")
            if path.is_symlink():raise ValueError("linked build entry")
            if path.is_dir():visit(path)
            elif path.suffix in (".js",".mjs",".cjs"):
                key=path.relative_to(root).as_posix()
                if len(found)>=MAX_FILES:raise ValueError("file count budget")
                digest,size=regular(path)
                total+=size
                if total>MAX_TOTAL:raise ValueError("total byte budget")
                found[key]=digest
    visit(root)
    return found


def review(plan,root):
    if not isinstance(plan,dict) or set(plan)!={"javascript"} or not isinstance(plan["javascript"],dict):
        raise ValueError("expected manifest object")
    a=plan["javascript"]
    if not a or len(a)>MAX_FILES:raise ValueError("nonempty bounded manifest")
    for path,digest in a.items():
        if (not isinstance(path,str) or not path.endswith((".js",".mjs",".cjs")) or
            any(x in ("",".","..") for x in path.split("/")) or "\\" in path or ":" in path or
            not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest)):
            raise ValueError("invalid manifest path/digest")
    b=snapshot(root)
    return {"matched":a==b,"missing":sorted(a.keys()-b.keys()),"unexpected":sorted(b.keys()-a.keys()),
            "changed":sorted(k for k in a.keys()&b.keys() if a[k]!=b[k])}


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate manifest key")
        out[k]=v
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--manifest-sha256",required=True)
    a=p.parse_args()
    try:
        raw=a.manifest.read_bytes()
        if len(raw)>MAX_BYTES or hashlib.sha256(raw).hexdigest()!=a.manifest_sha256:
            raise ValueError("approved manifest digest")
        result=review(json.loads(raw,object_pairs_hook=unique),a.output)
    except (OSError,ValueError,RecursionError):
        p.exit(2,"invalid or unavailable build evidence\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
