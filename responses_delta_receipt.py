"""Compare exact delivered text/argument fragments to done and terminal views."""
import argparse
import hashlib
import json
from pathlib import Path

from responses_lifecycle_receipt import read
from responses_output_receipt import assess as output_assess, observe as output_observe, digest

KINDS={
    "response.output_text.delta":("ResponseTextDeltaEvent","text","delta"),
    "response.output_text.done":("ResponseTextDoneEvent","text","done"),
    "response.function_call_arguments.delta":("ResponseFunctionCallArgumentsDeltaEvent","arguments","delta"),
    "response.function_call_arguments.done":("ResponseFunctionCallArgumentsDoneEvent","arguments","done"),
}


def observe(events):
    summary=output_observe(events)
    fragments=[]
    for event in events:
        if event.type not in KINDS:continue
        _,kind,phase=KINDS[event.type]
        if kind=="text" and event.logprobs:
            raise ValueError("logprobs outside scoped receipt")
        value=event.delta if phase=="delta" else (event.text if kind=="text" else event.arguments)
        fragments.append({"type":event.type,"class":type(event).__name__,"sequence":event.sequence_number,
                          "index":event.output_index,"content":event.content_index if kind=="text" else None,
                          "item_id":event.item_id,"value":value})
    return {"output":summary,"fragments":fragments}


def assess(approved,observed):
    if not isinstance(observed,dict) or set(observed)!={"output","fragments"}:
        raise ValueError("explicit item and fragment views required")
    base=output_assess(approved,observed["output"])
    records=observed["fragments"]
    if not isinstance(records,list) or len(records)>20000:raise ValueError("bounded fragment list")
    issues=[]
    if not base["matches"]:
        return {"matches":False,"output_matches":False,"issues":["output_mismatch"],
                "slot_count":0,"fragment_count":len(records),"dispatch_authorized":False,"settlement_proven":False}
    expected={}
    output=observed["output"];life=output["lifecycle"]
    limits={e["index"]:e["sequence"] for e in output["item_done"]}
    other_sequences=set(limits.values())|{e["sequence"] for e in life}
    for i,item in enumerate(output["terminal_items"]):
        if item["type"]=="message":
            for c,sha in enumerate(item["text_sha256"]):expected[(i,"text",c)]=(item["id"],sha)
        else:expected[(i,"arguments",None)]=(item["id"],item["arguments_sha256"])
    states={slot:{"hash":hashlib.sha256(),"done":False} for slot in expected}
    last=-1;total=0
    for r in records:
        if not isinstance(r,dict) or set(r)!={"type","class","sequence","index","content","item_id","value"}:
            raise ValueError("invalid fragment projection")
        typ=r["type"];seq=r["sequence"];idx=r["index"];content=r["content"]
        if not isinstance(typ,str) or typ not in KINDS or type(seq) is not int or type(idx) is not int or not isinstance(r["value"],str):
            raise ValueError("unsupported fragment projection")
        klass,kind,phase=KINDS[typ]
        if kind=="text" and type(content) is not int or kind=="arguments" and content is not None:
            raise ValueError("invalid slot coordinates")
        raw=r["value"].encode("utf8");total+=len(raw)
        if total>1024*1024:raise ValueError("fragment byte budget")
        if seq<=last or seq in other_sequences:issues.append("fragment_sequence_conflict")
        last=seq
        key=(idx,kind,content)
        if key not in expected:
            issues.append("unexpected_fragment_slot");continue
        owner,wanted=expected[key]
        if r["class"]!=klass:issues.append("wrong_fragment_class")
        if r["item_id"]!=owner:issues.append("fragment_owner_mismatch")
        if not life[0]["sequence"]<seq<limits[idx]:issues.append("fragment_outside_item_lifecycle")
        state=states[key]
        if state["done"]:
            issues.append("fragment_after_done");continue
        if phase=="delta":
            state["hash"].update(raw)
        else:
            if digest(r["value"])!=wanted:issues.append("slot_done_payload_mismatch")
            if state["hash"].hexdigest()!=wanted:issues.append("delta_payload_mismatch")
            state["done"]=True
    if any(not state["done"] for state in states.values()):issues.append("slot_done_missing")
    return {"matches":not issues,"output_matches":True,"issues":sorted(set(issues)),
            "slot_count":len(states),"fragment_count":len(records),
            "dispatch_authorized":False,"settlement_proven":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path);p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:
        raw,approved=read(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:raise ValueError("pin")
        _,observed=read(a.observed);result=assess(approved,observed)
    except (OSError,ValueError,TypeError,KeyError,RecursionError,UnicodeError):
        p.exit(2,"unavailable: invalid or unsupported fragment evidence\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matches"])


if __name__=="__main__":raise SystemExit(main())
