"""Stage a new exact JavaScript-only delivery from a pinned clean manifest."""
import argparse
import hashlib
import json
from pathlib import Path

from ts_emit_parity_receipt import review,snapshot,unique,MAX_BYTES,MAX_TOTAL


def stage(plan,source,dest):
    source=Path(source)
    dest=Path(dest)
    if dest.resolve().is_relative_to(source.resolve()):
        raise ValueError("staging directory must be outside the candidate")
    comparison=review(plan,source)
    if comparison["missing"] or comparison["changed"]:
        raise ValueError("approved generated files missing or changed")
    # Buffer only explicitly approved bytes, hash them independently of inventory.
    selected={}
    total=0
    for name,digest in plan["javascript"].items():
        p=source/name
        if any(item.is_symlink() for item in [p,*p.parents] if item!=source.parent):
            raise ValueError("linked candidate path")
        with p.open("rb") as f:raw=f.read(MAX_BYTES+1)
        total+=len(raw)
        if len(raw)>MAX_BYTES or total>MAX_TOTAL or hashlib.sha256(raw).hexdigest()!=digest:
            raise ValueError("source changed before staging")
        selected[name]=raw
    # The result is a new staging directory, not an atomic release publication.
    dest.mkdir(exist_ok=False)
    for name,raw in selected.items():
        out=dest/name
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open("xb") as f:
            if f.write(raw)!=len(raw):raise OSError("short write")
    if not review(plan,dest)["matched"]:
        raise ValueError("staged output does not match approved manifest")
    return {"matched":True,"staged_files":len(selected),"excluded_unapproved_js":comparison["unexpected"]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("candidate",type=Path)
    p.add_argument("stage",type=Path)
    p.add_argument("--manifest-sha256",required=True)
    a=p.parse_args()
    try:
        with a.manifest.open("rb") as f:raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES or hashlib.sha256(raw).hexdigest()!=a.manifest_sha256:
            raise ValueError("approved manifest digest")
        report=stage(json.loads(raw,object_pairs_hook=unique),a.candidate,a.stage)
    except (ValueError,OSError,RecursionError):
        p.exit(2,"staging unavailable; do not publish an incomplete directory\n")
    print(json.dumps(report,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
