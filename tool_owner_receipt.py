"""Compare one projected chat stream with independently approved call ownership."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

LIMIT=512*1024


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON member")
        out[k]=v
    return out


def text(x,limit=4096):
    if not isinstance(x,str) or len(x.encode("utf-8"))>limit:
        raise ValueError("bounded UTF-8 text required")
    return x


def index(x):
    if type(x) is not int or not 0<=x<=255:raise ValueError("invalid index")
    return x


def digest(x):
    return hashlib.sha256(x.encode("utf-8")).hexdigest()


def review(plan,events):
    if not isinstance(plan,dict) or set(plan)!={"choices","calls"}:
        raise ValueError("invalid approved plan")
    choices=plan["choices"];calls=plan["calls"]
    if not isinstance(choices,list) or not 1<=len(choices)<=32 or not isinstance(calls,list) or not 1<=len(calls)<=128:
        raise ValueError("invalid expected inventory")
    wanted={index(x) for x in choices}
    if len(wanted)!=len(choices):raise ValueError("duplicate expected choice")
    expected={}
    for row in calls:
        if not isinstance(row,dict) or set(row) not in (
                {"choice","tool","id","name","arguments_sha256"},
                {"choice","tool","id","name","arguments_sha256","name_policy"}):
            raise ValueError("invalid expected call")
        key=(index(row["choice"]),index(row["tool"]))
        if key[0] not in wanted or key in expected or not text(row["id"],256) or not text(row["name"],256):
            raise ValueError("ambiguous approved owner")
        if not re.fullmatch("[0-9a-f]{64}",text(row["arguments_sha256"],64)):
            raise ValueError("invalid approved digest")
        if "name_policy" in row:
            if row["name_policy"] not in ("stable","append") or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",row["name"]):
                raise ValueError("invalid explicit name policy")
        expected[key]=row
    if {c for c,t in expected}!=wanted or len({row["id"] for row in expected.values()})!=len(expected):
        raise ValueError("each choice requires a call and globally distinct expected call IDs")
    if not isinstance(events,list) or len(events)>4096:raise ValueError("event budget")
    problems=Counter();finished=set();slots={};seen_ids=set();total=0
    for event in events:
        if not isinstance(event,dict) or "choice" not in event or "kind" not in event:
            raise ValueError("invalid event shape")
        choice=index(event["choice"])
        if choice not in wanted:problems["unexpected_choice"]+=1
        if event["kind"]=="finish":
            if set(event)!={"kind","choice","reason"} or not text(event["reason"],64):
                raise ValueError("invalid finish")
            if choice in finished:problems["duplicate_finish"]+=1
            finished.add(choice)
            if event["reason"]!="tool_calls":problems["wrong_finish_reason"]+=1
            continue
        if event["kind"]!="delta" or set(event)!={"kind","choice","tool","id","name","fragment"}:
            raise ValueError("invalid delta")
        key=(choice,index(event["tool"]))
        fragment=text(event["fragment"])
        total+=len(fragment.encode("utf-8"))
        if total>LIMIT:raise ValueError("aggregate argument byte budget")
        for k in ("id","name"):
            if event[k] is not None and not text(event[k],256):raise ValueError("empty identity")
        if choice in finished:problems["after_finish"]+=1
        if key not in expected:problems["unexpected_slot"]+=1
        if key not in slots:
            if event["id"] is None or event["name"] is None:problems["missing_start_identity"]+=1
            if event["id"] is not None:
                if event["id"] in seen_ids:problems["duplicate_call_id"]+=1
                seen_ids.add(event["id"])
            slots[key]={"id":event["id"],"names":[],"fragments":[]}
        else:
            # ID immutability is never relaxed. The original one-name
            # contract is also unchanged unless the approved call opts in.
            if event["id"] is not None or (event["name"] is not None and
                                            "name_policy" not in expected.get(key,{})):
                problems["repeated_identity"]+=1
        if event["name"] is not None:
            names=slots[key]["names"]
            if len(names)>=64:raise ValueError("name fragment budget")
            names.append(event["name"])
        slots[key]["fragments"].append(fragment)
    problems["missing_finish"]+=len(wanted-finished)
    problems["missing_slot"]+=len(expected.keys()-slots.keys())
    for key in expected.keys()&slots.keys():
        a,b=expected[key],slots[key]
        policy=a.get("name_policy")
        names=b["names"]
        name_matches=bool(names) and names[0]==a["name"]
        if policy is not None:
            valid_parts=bool(names) and all(re.fullmatch(r"[A-Za-z0-9_-]{1,64}",x) for x in names)
            if policy=="stable":
                name_matches=valid_parts and all(x==a["name"] for x in names)
            else:
                name_matches=valid_parts and "".join(names)==a["name"]
        if a["id"]!=b["id"] or not name_matches:problems["identity_mismatch"]+=1
        if a["arguments_sha256"]!=digest("".join(b["fragments"])):problems["arguments_mismatch"]+=1
    counts={k:v for k,v in sorted(problems.items()) if v}
    return {"matched":not counts,"expected_calls":len(expected),"observed_slots":len(slots),
            "expected_choices":len(wanted),"observed_finishes":len(finished),"problems":counts}


def reject_constant(_):
    raise ValueError("nonfinite")


def read_bytes(path):
    with path.open("rb") as stream:raw=stream.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError("file budget")
    return raw


def parse(raw):
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=reject_constant)


def read(path):
    return parse(read_bytes(path))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("events",type=Path)
    p.add_argument("--require-plan-sha256",help="independently approved exact plan bytes")
    a=p.parse_args()
    try:
        raw=read_bytes(a.approved)
        pin=hashlib.sha256(raw).hexdigest()
        if a.require_plan_sha256 is not None and a.require_plan_sha256!=pin:
            raise ValueError("approved plan hash mismatch")
        r=review(parse(raw),read(a.events))
        if a.require_plan_sha256 is not None:r["plan_sha256"]=pin
    except (OSError,ValueError,UnicodeError,RecursionError):
        p.exit(2,"tool ownership receipt unavailable\n")
    print(json.dumps(r,sort_keys=True))
    return int(not r["matched"])


if __name__=="__main__":raise SystemExit(main())
