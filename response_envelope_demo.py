"""Replay pinned fictional body bytes and previously captured SDK verdicts."""
import argparse
import hashlib
import json
from pathlib import Path
from response_envelope_receipt import classify


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run(root, pin):
    root=Path(root)
    raw=(root/"manifest.json").read_bytes()
    if sha(raw)!=pin:
        raise ValueError("manifest pin")
    plan=json.loads(raw)
    if len(plan["cases"])!=22:
        raise ValueError("case roster")
    expected={}
    names=set()
    for row in plan["cases"]:
        name=row["file"]
        if Path(name).name!=name or name in names:
            raise ValueError("body filename")
        names.add(name)
        body=(root/name).read_bytes()
        if sha(body)!=row["sha256"]:
            raise ValueError("body pin")
        verdict=classify(row["status"],body,row["kind"])
        if verdict["outcome"]!=row["outcome"]:
            raise ValueError("independent body verdict")
        expected[(row["kind"],row["case"])]=row["outcome"]
    captured=0
    for filename,digest in plan["captures"].items():
        if Path(filename).name!=filename:
            raise ValueError("capture filename")
        content=(root/filename).read_bytes()
        if sha(content)!=digest:
            raise ValueError("capture pin")
        data=json.loads(content)
        rows=data["cases"]
        if len(rows)!=22 or len({(r["kind"],r["case"]) for r in rows})!=22:
            raise ValueError("captured roster")
        for row in rows:
            if row["outcome"]!=expected[(row["kind"],row["case"])] or row["calls"]!=1:
                raise ValueError("captured verdict")
            if filename.startswith("response-envelope-gate-") and row["parsed"]!=(row["outcome"]=="content_envelope"):
                raise ValueError("captured gate decision")
            captured+=1
    return dict(accepted=True,body_cases=len(expected),captured_verdicts=captured,
                admitted_text_cases=sum(v=="content_envelope" for v in expected.values()))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest-sha256",required=True)
    p.add_argument("--directory",type=Path,default=Path("."))
    args=p.parse_args()
    try:
        result=run(args.directory,args.manifest_sha256)
    except (OSError,ValueError,KeyError,TypeError):
        print(json.dumps({"accepted":False,"error":"invalid evidence"}));return 2
    print(json.dumps(result,sort_keys=True));return 0


if __name__=="__main__":
    raise SystemExit(main())
