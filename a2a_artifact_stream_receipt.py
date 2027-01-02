"""Verify a bounded, approved single-generation text-artifact stream and final snapshot."""
import argparse,hashlib,json
from pathlib import Path


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON member")
        out[k]=v
    return out


def review(plan,capture):
    if (type(plan) is not dict or set(plan)!={"task_id","context_id","artifacts"}
        or any(type(plan[k]) is not str or not plan[k] for k in ("task_id","context_id"))
        or type(plan["artifacts"]) is not dict or not 1<=len(plan["artifacts"])<=128):
        raise ValueError("invalid approved roster")
    expected=plan["artifacts"]
    if any(type(k) is not str or not k or type(chunks) is not list or not chunks or len(chunks)>128
           or any(type(parts) is not list or not parts or any(type(s) is not str for s in parts) for parts in chunks)
           for k,chunks in expected.items()):
        raise ValueError("explicit text parts required")
    if (type(capture) is not dict or set(capture)!={"events","snapshot"} or type(capture["events"]) is not list
        or len(capture["events"])>16384 or type(capture["snapshot"]) is not dict):
        raise ValueError("invalid capture")
    pos=dict.fromkeys(expected,0)
    problems=[]
    for i,e in enumerate(capture["events"]):
        if (type(e) is not dict or set(e)!={"task_id","context_id","artifact_id","append","last_chunk","parts"}
            or any(type(e[k]) is not str for k in ("task_id","context_id","artifact_id"))
            or any(type(e[k]) is not bool for k in ("append","last_chunk"))
            or type(e["parts"]) is not list or any(type(v) is not str for v in e["parts"])):
            raise ValueError("invalid text event")
        if (e["task_id"],e["context_id"])!=(plan["task_id"],plan["context_id"]):
            problems.append([i,"task_or_context"]);continue
        a=e["artifact_id"]
        if a not in expected:problems.append([i,"unexpected_artifact"]);continue
        j=pos[a];pos[a]+=1
        if j>=len(expected[a]):problems.append([i,"extra_chunk"]);continue
        if e["append"]!=(j>0):problems.append([i,"append_flag"])
        if e["last_chunk"]!=(j==len(expected[a])-1):problems.append([i,"last_chunk_flag"])
        if e["parts"]!=expected[a][j]:problems.append([i,"text_parts"])
    missing=[a for a in expected if pos[a]<len(expected[a])]
    snap=capture["snapshot"]
    if any(type(a) is not str or type(parts) is not list or any(type(s) is not str for s in parts) for a,parts in snap.items()):
        raise ValueError("invalid snapshot")
    wanted={a:[s for chunk in chunks for s in chunk] for a,chunks in expected.items()}
    mismatch=sorted(a for a in set(wanted)|set(snap) if wanted.get(a)!=snap.get(a))
    return dict(accepted=not problems and not missing and not mismatch,event_problems=problems,missing_artifacts_or_chunks=missing,snapshot_mismatch=mismatch)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan",type=Path);p.add_argument("capture",type=Path);p.add_argument("--sha256",required=True);a=p.parse_args()
    def load(path,pin=None):
        with path.open("rb") as f:b=f.read(4*1024*1024+1)
        if len(b)>4*1024*1024 or (pin is not None and hashlib.sha256(b).hexdigest()!=pin):raise ValueError("budget or pin")
        return json.loads(b,object_pairs_hook=unique)
    try:r=review(load(a.plan,a.sha256),load(a.capture))
    except (ValueError,TypeError,KeyError,OSError):
        print(json.dumps({"accepted":False,"error":"invalid or unavailable evidence"}));return 2
    print(json.dumps(r));return int(not r["accepted"])
if __name__=="__main__":raise SystemExit(main())
