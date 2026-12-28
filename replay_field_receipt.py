"""Compare opaque approved tool-turn replay field digests with captured messages."""
import argparse
import hashlib
import json
from pathlib import Path

FIELDS=("reasoning_content","reasoning","thinking_blocks")
MAX_BYTES=4*1024*1024


def sha(text):
    if type(text) is not str: raise ValueError("opaque text")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def field_sha(key,value):
    if key != "thinking_blocks":
        return sha(value)
    if type(value) is not list or not value or len(value)>4096 or any(type(x) is not dict for x in value):
        raise ValueError("opaque block sequence")
    # Canonicalize object key order, but preserve array order and values.
    return sha(json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False))


def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result: raise ValueError("duplicate JSON key")
        result[k]=v
    return result


def load(path):
    with Path(path).open("rb") as f:b=f.read(MAX_BYTES+1)
    if len(b)>MAX_BYTES:raise ValueError("input budget")
    return b,json.loads(b,object_pairs_hook=unique)


def rows_from_messages(messages):
    if type(messages) is not list or len(messages)>4096:raise ValueError("messages")
    rows=[]; seen=set(); unowned=0
    for m in messages:
        if type(m) is not dict:raise ValueError("message")
        fields={k:field_sha(k,m[k]) for k in FIELDS if k in m}
        calls=m.get("tool_calls",[])
        if type(calls) is not list:raise ValueError("tool calls")
        if not calls:
            if fields:unowned+=1
            continue
        if m.get("role")!="assistant":raise ValueError("tool owner")
        ids=[]
        for call in calls:
            if type(call) is not dict or type(call.get("id")) is not str or not call["id"] or call["id"] in seen:
                raise ValueError("ambiguous call id")
            seen.add(call["id"]);ids.append(call["id"])
        rows.append({"call_ids":ids,"fields":fields})
    return rows,unowned


def review(contract,messages):
    if type(contract) is not dict or set(contract)!={"schema","turns"} or contract["schema"]!="handoffcut.tool-replay-fields.v1":
        raise ValueError("contract")
    turns=contract["turns"]
    if type(turns) is not list or len(turns)>4096:raise ValueError("turn list")
    seen=set()
    for t in turns:
        if type(t) is not dict or set(t)!={"call_ids","fields"} or type(t["call_ids"]) is not list or not t["call_ids"]:
            raise ValueError("turn")
        for cid in t["call_ids"]:
            if type(cid) is not str or not cid or cid in seen:raise ValueError("call id")
            seen.add(cid)
        if type(t["fields"]) is not dict or any(k not in FIELDS or type(v) is not str or len(v)!=64 or any(c not in "0123456789abcdef" for c in v) for k,v in t["fields"].items()):
            raise ValueError("field digest")
    observed,unowned=rows_from_messages(messages)
    mismatched=[i for i in range(max(len(turns),len(observed))) if i>=len(turns) or i>=len(observed) or turns[i]!=observed[i]]
    return {"matched":not mismatched and unowned==0,"mismatched_turn_ordinals":mismatched,
            "unowned_field_messages":unowned,"approved_turns":len(turns),"observed_turns":len(observed)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract");p.add_argument("messages");p.add_argument("--require-contract-sha256",required=True)
    a=p.parse_args()
    try:
        b,c=load(a.contract)
        if hashlib.sha256(b).hexdigest()!=a.require_contract_sha256:raise ValueError("pin")
        _,m=load(a.messages);result=review(c,m)
    except (ValueError,OSError,UnicodeError,RecursionError):
        p.exit(2,"replay evidence unavailable\n")
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
