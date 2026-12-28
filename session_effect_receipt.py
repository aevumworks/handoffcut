"""Compare independently pinned completed-effect identities with one scoped SDK history.

No action, repair, retry or dispatch is authorized by a matching receipt.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from turn_prefix_receipt import decode, read

HEX=re.compile(r'[0-9a-f]{64}\Z')
IDENT=re.compile(r'[A-Za-z0-9_.:-]{1,128}\Z')
RECORD_FIELDS={"call_id","tool_name","arguments_sha256","result_sha256"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def token(value):
    if not isinstance(value,str) or not IDENT.fullmatch(value):
        raise ValueError("bounded identity required")
    return value


def digest(value):
    if not isinstance(value,str) or not HEX.fullmatch(value):
        raise ValueError("hex digest required")
    return value


def raw_text(value):
    if not isinstance(value,str):
        raise ValueError("ordinary text required")
    raw=value.encode("utf8")
    if len(raw)>64*1024:
        raise ValueError("text byte budget")
    return raw


def review(contract_raw,history_raw,pin):
    if digest(pin)!=sha(contract_raw):raise ValueError("independent effect pin mismatch")
    contract,history=decode(contract_raw),decode(history_raw)
    if not isinstance(contract,dict) or set(contract)!={"schema","session_id","checkpoint_id","effects"} or contract["schema"]!="handoffcut.session-effect.v1":
        raise ValueError("invalid effect contract")
    if not isinstance(history,dict) or set(history)!={"session_id","checkpoint_id","capture_complete","items"} or type(history["capture_complete"]) is not bool:
        raise ValueError("invalid history capture")
    binding=all([token(contract[k])==token(history[k]) for k in ("session_id","checkpoint_id")])
    expected=contract["effects"]
    if not isinstance(expected,list) or len(expected)>512:raise ValueError("effect roster budget")
    roster={}
    for idx,effect in enumerate(expected):
        if not isinstance(effect,dict) or set(effect)!=RECORD_FIELDS:raise ValueError("invalid effect record")
        cid=token(effect["call_id"])
        if cid in roster:raise ValueError("duplicate independent effect identity")
        roster[cid]=(idx,token(effect["tool_name"]),digest(effect["arguments_sha256"]),digest(effect["result_sha256"]))
    items=history["items"]
    if not isinstance(items,list) or len(items)>2048:raise ValueError("history roster budget")
    calls={};results={};problems={}
    for i,item in enumerate(items):
        if not isinstance(item,dict):raise ValueError("invalid history item")
        kind=item.get("type")
        if kind=="message":
            # Ordinary messages are not evidence of a tool effect.
            if item.get("role") not in ("user","assistant","system","developer"):raise ValueError("unsupported message")
            continue
        if kind not in ("function_call","function_call_result"):raise ValueError("unsupported history item kind")
        cid=token(item.get("callId"));name=token(item.get("name"));status=item.get("status")
        if not isinstance(status,str):raise ValueError("tool completion status required")
        if kind=="function_call":
            raw=raw_text(item.get("arguments"))
            if not isinstance(decode(raw),dict):raise ValueError("object argument required")
            target=calls
        else:
            output=item.get("output")
            if not isinstance(output,dict) or set(output)!={"type","text"} or output["type"]!="text":
                raise ValueError("only ordinary text tool results supported")
            raw=raw_text(output["text"]);target=results
        if cid in target:
            problems.setdefault(cid,set()).add("duplicate_"+("call" if kind=="function_call" else "result"))
        else:target[cid]=(i,name,status,sha(raw))
    # The independent roster covers this selected history window; do not infer
    # that unrelated or omitted earlier actions were reconciled.
    approved=[]
    for cid,(ordinal,name,args,result) in roster.items():
        c,r=calls.get(cid),results.get(cid)
        issues=problems.get(cid,set()).copy()
        if c is None:issues.add("missing_call")
        if r is None:issues.add("missing_result")
        if c is not None:
            if c[1]!=name:issues.add("call_tool_mismatch")
            if c[2]!="completed":issues.add("call_not_completed")
            if c[3]!=args:issues.add("arguments_mismatch")
        if r is not None:
            if r[1]!=name:issues.add("result_tool_mismatch")
            if r[2]!="completed":issues.add("result_not_completed")
            if r[3]!=result:issues.add("result_mismatch")
        if c is not None and r is not None and r[0]<=c[0]:issues.add("result_before_call")
        approved.append({"ordinal":ordinal,"matches":not issues,"issues":sorted(issues)})
    unexpected=set(calls)|set(results)
    unexpected-=set(roster)
    matches=binding and history["capture_complete"] and not unexpected and all(a["matches"] for a in approved)
    return {"scope":"selected_completed_effect_history","matches":matches,"contract_sha256":pin,
            "binding_matches":binding,"capture_complete":history["capture_complete"],
            "expected_effect_count":len(roster),"observed_call_count":len(calls),
            "observed_result_count":len(results),"unexpected_identity_count":len(unexpected),
            "duplicate_identity_count":len(problems),"effects":approved,
            "dispatch_authorized":False,"replay_authorized":False}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("effects",type=Path);p.add_argument("history",type=Path)
    p.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args(argv)
    try:result=review(read(a.effects),read(a.history),a.require_contract_sha256)
    except (OSError,ValueError,TypeError,RecursionError,OverflowError):
        print("Invalid, unsupported or unpinned session effect evidence.",file=sys.stderr);return 2
    print(json.dumps(result,sort_keys=True,indent=2));return int(not result["matches"])


if __name__=="__main__":raise SystemExit(main())
