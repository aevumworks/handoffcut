"""Read-only review of a captured, settled Agents SDK session tool-call boundary.

The output is an observation, never approval, a lock or permission to dispatch.
"""
import argparse
import hashlib
import json
from pathlib import Path

MAX_BYTES=2*1024*1024
MAX_ITEMS=4096


def review(items):
    if type(items) is not list or len(items)>MAX_ITEMS:
        raise ValueError("bounded session item list required")
    pending=set()
    seen=set()
    collecting=False
    for index,item in enumerate(items):
        if type(item) is not dict or type(item.get("type")) is not str:
            raise ValueError("item type required")
        kind=item["type"]
        if kind=="message":
            if item.get("role") not in ("user","assistant","system","developer"):
                raise ValueError("unsupported message role")
            if pending:
                return outcome("invalid",len(pending),index,"message_between_call_and_result")
            collecting=False
            continue
        if kind not in ("function_call","function_call_result"):
            raise ValueError("unsupported item type")
        call_id=item.get("callId")
        if type(call_id) is not str or not 1<=len(call_id)<=256:
            raise ValueError("call ID required")
        if kind=="function_call":
            if call_id in seen:
                return outcome("invalid",len(pending),index,"duplicate_call")
            if pending and not collecting:
                return outcome("invalid",len(pending),index,"new_call_between_results")
            pending.add(call_id)
            seen.add(call_id)
            collecting=True
        else:
            collecting=False
            if call_id not in pending:
                return outcome("invalid",len(pending),index,"unmatched_result")
            pending.remove(call_id)
    return outcome("pending" if pending else "settled",len(pending),None,None)


def outcome(state,pending,index,reason):
    return {"state":state,"unmatched_calls":pending,"first_conflict_index":index,
            "reason":reason,"dispatch_authorized":False,"approval_authorized":False}


def unique_object(pairs):
    result={}
    for k,v in pairs:
        if k in result:
            raise ValueError("duplicate JSON key")
        result[k]=v
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot",type=Path)
    p.add_argument("--require-snapshot-sha256",required=True)
    a=p.parse_args()
    try:
        with a.snapshot.open("rb") as f:
            raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES or hashlib.sha256(raw).hexdigest()!=a.require_snapshot_sha256:
            raise ValueError("snapshot size or digest")
        result=review(json.loads(raw,object_pairs_hook=unique_object))
    except (ValueError,OSError,TypeError,UnicodeError,RecursionError):
        p.exit(2,"session boundary evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return 0 if result["state"]=="settled" else 1


if __name__=="__main__":
    raise SystemExit(main())
