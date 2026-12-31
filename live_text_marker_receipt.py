"""Read-only diagnostic: tool-like text in a captured turn is not a structured call."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES=1024*1024
MAX_EVENTS=4096
NAME=re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}\Z")
MARKER=re.compile(r"(?<![A-Za-z0-9_])call:([A-Za-z_][A-Za-z0-9_]{0,63})\{")


def review(plan,events):
    if type(plan) is not dict or set(plan)!={"declared_names"}:
        raise ValueError("explicit declared-name roster")
    names=plan["declared_names"]
    if (type(names) is not list or not 1<=len(names)<=256 or
        any(type(n) is not str or not NAME.fullmatch(n) for n in names) or len(set(names))!=len(names)):
        raise ValueError("bounded unique declared names")
    if type(events) is not list or not 1<=len(events)<=MAX_EVENTS:
        raise ValueError("one bounded captured turn")
    declared=set(names);pieces=[];length=0;structured=Counter();complete=False;interrupted=False
    for event in events:
        if complete or type(event) is not dict or set(event)!={"output_fragment","structured_names","turn_complete","interrupted"}:
            raise ValueError("single ordered turn projection")
        fragment,calls,done,cut=(event[k] for k in ("output_fragment","structured_names","turn_complete","interrupted"))
        if ((fragment is not None and type(fragment) is not str)
            or type(calls) is not list or len(calls)>256 or
            any(n is not None and (type(n) is not str or not NAME.fullmatch(n)) for n in calls)
            or type(done) is not bool or type(cut) is not bool):
            raise ValueError("invalid projected event")
        if fragment is not None:
            length+=len(fragment)
            if length>262144:raise ValueError("bounded output text")
            pieces.append(fragment)
        structured.update(calls)
        complete=done;interrupted|=cut
    # Only the literal tool-like name prefix is inspected; arguments are never
    # parsed, retained in the receipt, routed, executed, or used to decide retry.
    markers=Counter(m.group(1) for m in MARKER.finditer("".join(pieces)) if m.group(1) in declared)
    distinct_without_event=set(markers)-set(structured)
    return {"scope":"one_observed_turn_possible_text_marker_only",
            "turn_complete":complete,"interrupted":interrupted,
            "declared_marker_occurrences":sum(markers.values()),
            "structured_call_events":sum(structured.values()),
            "unknown_structured_name_events":sum(v for k,v in structured.items() if k not in declared),
            "marker_names_without_structured_name":len(distinct_without_event),
            "possible_text_only_marker":bool(distinct_without_event),
            "tool_execution_verified":False,"retry_suggested":False}


def unique(pairs):
    out={}
    for key,val in pairs:
        if key in out:raise ValueError("duplicate JSON member")
        out[key]=val
    return out


def read(path):
    with path.open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("capture byte budget")
    return raw,json.loads(raw.decode("utf8"),object_pairs_hook=unique)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path);p.add_argument("events",type=Path);p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        raw,plan=read(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError("approved roster pin")
        _,events=read(a.events);r=review(plan,events)
    except (ValueError,TypeError,OSError,UnicodeError,RecursionError):
        p.exit(2,"live marker evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return 0


if __name__=="__main__":raise SystemExit(main())
