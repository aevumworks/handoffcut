"""Check a selected first-request/action observation against a pinned intent.

A matched receipt is not permission to dispatch; no tool or network is used.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from first_request_receipt import compare as compare_messages
from turn_prefix_receipt import decode,read

IDENTITIES=("operation_id","request_id","call_id","tool_name")
CONTRACT=set(IDENTITIES)|{"schema","user_messages","arguments_sha256"}
CAPTURE=set(IDENTITIES)|{"user_messages","arguments","capture_complete"}

def text(value):
    if not isinstance(value,str) or not value or len(value.encode("utf-8"))>256:
        raise ValueError("invalid selected identity")
    return value

def review(contract_raw,capture_raw,pin):
    if not re.fullmatch("[0-9a-f]{64}",pin) or hashlib.sha256(contract_raw).hexdigest()!=pin:
        raise ValueError("approved intent pin mismatch")
    a,b=decode(contract_raw),decode(capture_raw)
    if not isinstance(a,dict) or set(a)!=CONTRACT or a["schema"]!="handoffcut.first-action.v1":
        raise ValueError("invalid approved intent")
    if not isinstance(b,dict) or set(b)!=CAPTURE or type(b["capture_complete"]) is not bool:
        raise ValueError("invalid observation")
    identities={k:text(a[k])==text(b[k]) for k in IDENTITIES}
    first=compare_messages(a["user_messages"],b["user_messages"])
    approved=a["arguments_sha256"]
    raw=b["arguments"]
    if not isinstance(approved,str) or not re.fullmatch("[0-9a-f]{64}",approved) or not isinstance(raw,str):
        raise ValueError("invalid argument identity")
    encoded=raw.encode("utf-8")
    if len(encoded)>64*1024 or not isinstance(decode(encoded),dict):
        raise ValueError("bounded complete JSON object required")
    observed=hashlib.sha256(encoded).hexdigest()
    fields={"user_messages":first["matches"],"raw_arguments":approved==observed,**identities}
    return {"scope":"selected_first_request_and_one_call","matches":all(fields.values()) and b["capture_complete"],
            "capture_complete":b["capture_complete"],"fields_match":fields,"first_request":first,
            "approved_arguments_sha256":approved,"observed_arguments_sha256":observed,
            "dispatch_authorized":False,"replay_authorized":False}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args(argv)
    try:result=review(read(a.approved),read(a.observed),a.require_contract_sha256)
    except (OSError,ValueError,TypeError,RecursionError,OverflowError):
        print("Invalid, incomplete-shaped or unpinned first-action receipt.",file=sys.stderr);return 2
    print(json.dumps(result,sort_keys=True,indent=2));return int(not result["matches"])

if __name__=="__main__":raise SystemExit(main())
