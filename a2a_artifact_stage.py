"""Stage a text-only artifact stream until complete, allowing arbitrary part grouping."""
import argparse
import hashlib
import json
from pathlib import Path
from a2a_artifact_stream_receipt import unique

LIMIT=4*1024*1024

class Rejected(ValueError):
    pass

def approved(plan):
    if (type(plan) is not dict or set(plan)!={"task_id","context_id","artifacts"}
        or any(type(plan[k]) is not str or not plan[k] for k in ("task_id","context_id"))
        or type(plan["artifacts"]) is not dict or not 1<=len(plan["artifacts"])<=128):
        raise ValueError("invalid approved flat part roster")
    wanted=plan["artifacts"]
    for a,s in wanted.items():
        if type(a) is not str or not a or type(s) is not list or not 1<=len(s)<=4096 or any(type(x) is not str for x in s):
            raise ValueError("invalid artifact part roster")
    return wanted

def stage(plan,events):
    """Do not emit a result until iterator EOF and all planned artifacts settle exactly."""
    wanted=approved(plan)
    actual={a:[] for a in wanted}
    total=0
    for i,e in enumerate(events):
        if i>=16384:raise Rejected("event budget")
        if (type(e) is not dict or set(e)!={"task_id","context_id","artifact_id","append","last_chunk","parts"}
            or any(type(e[k]) is not str for k in ("task_id","context_id","artifact_id"))
            or any(type(e[k]) is not bool for k in ("append","last_chunk"))
            or type(e["parts"]) is not list or not e["parts"] or any(type(v) is not str for v in e["parts"])):
            raise Rejected("invalid event")
        if (e["task_id"],e["context_id"])!=(plan["task_id"],plan["context_id"]):raise Rejected("wrong owner")
        a=e["artifact_id"]
        if a not in wanted:raise Rejected("unknown artifact")
        seen=len(actual[a]);part=e["parts"];end=seen+len(part)
        if seen==len(wanted[a]) or end>len(wanted[a]):raise Rejected("excess part")
        if e["append"]!=(seen>0) or e["last_chunk"]!=(end==len(wanted[a])):raise Rejected("wrong settlement flags")
        if part!=wanted[a][seen:end]:raise Rejected("wrong text part")
        total+=sum(len(s.encode("utf-8")) for s in part)
        if total>LIMIT:raise Rejected("content budget")
        actual[a].extend(part)
    if any(len(actual[a])!=len(wanted[a]) for a in wanted):raise Rejected("incomplete EOF")
    return dict(task_id=plan["task_id"],context_id=plan["context_id"],artifacts=actual)

def jsonl(path):
    total=0
    with path.open("rb") as f:
        while True:
            b=f.readline(65537)
            if not b:return
            total+=len(b)
            if len(b)>65536 or total>LIMIT:raise Rejected("wire budget")
            try:yield json.loads(b,object_pairs_hook=unique)
            except (ValueError,UnicodeError):raise Rejected("invalid JSONL event") from None

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan",type=Path);p.add_argument("events",type=Path);p.add_argument("--sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f:b=f.read(LIMIT+1)
        if len(b)>LIMIT or hashlib.sha256(b).hexdigest()!=a.sha256:raise ValueError("budget or pin")
        plan=json.loads(b,object_pairs_hook=unique);approved(plan)
        result=stage(plan,jsonl(a.events))
    except Rejected:
        print(json.dumps({"accepted":False,"error":"stream rejected"}));return 1
    except (OSError,ValueError,KeyError,TypeError):
        print(json.dumps({"accepted":False,"error":"invalid or unavailable evidence"}));return 2
    print(json.dumps({"accepted":True,"snapshot":result},ensure_ascii=True));return 0
if __name__=="__main__":raise SystemExit(main())
