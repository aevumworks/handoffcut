"""Reconcile scoped Responses item.done projections with the final output list."""
import argparse
import hashlib
import json
from pathlib import Path

from responses_lifecycle_receipt import assess as lifecycle_assess, read, project

HEX=set("0123456789abcdef")


def digest(value):
    if not isinstance(value,str):raise ValueError("expected exact text")
    return hashlib.sha256(value.encode("utf8")).hexdigest()


def item_projection(item):
    kind=getattr(item,"type",None)
    if kind=="message" and type(item).__name__=="ResponseOutputMessage":
        if item.role!="assistant" or not item.content:
            raise ValueError("only nonempty assistant text messages supported")
        text=[]
        for part in item.content:
            if type(part).__name__!="ResponseOutputText" or part.type!="output_text" or part.annotations or part.logprobs:
                raise ValueError("only unannotated text projection supported")
            text.append(digest(part.text))
        data={"text_sha256":text,"phase":item.phase}
    elif kind=="function_call" and type(item).__name__=="ResponseFunctionToolCall":
        if item.namespace is not None or item.async_ is not None or item.caller is not None:
            raise ValueError("only ordinary direct function calls supported")
        data={"call_id":item.call_id,"name":item.name,"arguments_sha256":digest(item.arguments)}
    else:raise ValueError("unsupported output item")
    return {"type":kind,"class":type(item).__name__,"id":item.id,"status":item.status,**data}


def valid(item):
    if not isinstance(item,dict):raise ValueError("invalid item projection")
    common={"type","class","id","status"}
    if not all(isinstance(item.get(k),str) and item[k] for k in ("id","type","class")):
        raise ValueError("missing item identity")
    def hexval(s):return isinstance(s,str) and len(s)==64 and all(c in HEX for c in s)
    if item["type"]=="message":
        if (set(item)!=common|{"text_sha256","phase"} or item["class"]!="ResponseOutputMessage" or
            item["phase"] not in (None,"commentary","final_answer") or
            not isinstance(item["text_sha256"],list) or not item["text_sha256"] or
            not all(hexval(s) for s in item["text_sha256"])):raise ValueError("invalid message projection")
    elif item["type"]=="function_call":
        if (set(item)!=common|{"call_id","name","arguments_sha256"} or item["class"]!="ResponseFunctionToolCall" or
            not all(isinstance(item[k],str) and item[k] for k in ("call_id","name")) or
            not hexval(item["arguments_sha256"])):raise ValueError("invalid function projection")
    else:raise ValueError("unsupported output type")
    return item["status"]=="completed"


def assess(approved,observed):
    if not isinstance(observed,dict) or set(observed)!={"lifecycle","item_done","terminal_items"}:
        raise ValueError("explicit lifecycle and both item views required")
    life=lifecycle_assess(approved,observed["lifecycle"])
    done=observed["item_done"];terminal=observed["terminal_items"]
    if not isinstance(done,list) or not isinstance(terminal,list) or len(done)>1024 or len(terminal)>1024:
        raise ValueError("bounded item rosters required")
    issues=[]
    if not life["matches"]:issues.append("lifecycle_mismatch")
    indexed={};last_done=-1
    for event in done:
        if not isinstance(event,dict) or set(event)!={"class","sequence","index","item"}:
            raise ValueError("invalid done event")
        index=event["index"];sequence=event["sequence"]
        if type(index) is not int or not 0<=index<1024 or type(sequence) is not int or sequence<0:
            raise ValueError("invalid done coordinates")
        if sequence<=last_done:issues.append("done_sequence_not_increasing")
        last_done=sequence
        if index in indexed:issues.append("duplicate_done_index")
        indexed[index]=event["item"]
        if event["class"]!="ResponseOutputItemDoneEvent":issues.append("wrong_done_class")
        if life["matches"] and not observed["lifecycle"][0]["sequence"]<sequence<observed["lifecycle"][1]["sequence"]:
            issues.append("done_outside_lifecycle")
        if not valid(event["item"]):issues.append("incomplete_done_item")
    if not terminal:issues.append("empty_output_not_supported")
    for item in terminal:
        if not valid(item):issues.append("incomplete_terminal_item")
    ids=[i["id"] for i in terminal]
    calls=[i["call_id"] for i in terminal if i["type"]=="function_call"]
    if len(set(ids))!=len(ids) or len(set(calls))!=len(calls):issues.append("duplicate_terminal_identity")
    if set(indexed)!=set(range(len(terminal))):issues.append("item_index_roster_mismatch")
    mismatches=[i for i in sorted(set(indexed)&set(range(len(terminal)))) if indexed[i]!=terminal[i]]
    if mismatches:issues.append("done_terminal_payload_mismatch")
    return {"matches":not issues,"lifecycle_matches":life["matches"],"issues":sorted(set(issues)),
            "done_count":len(done),"terminal_count":len(terminal),"mismatching_indices":mismatches,
            "dispatch_authorized":False,"settlement_proven":False}


def observe(events):
    life=[];done=[];terminal=[]
    for event in events:
        if event.type in ("response.created","response.completed","response.failed","response.incomplete"):
            life.append(project(event))
            if event.type=="response.completed":terminal=[item_projection(item) for item in event.response.output]
        elif event.type=="response.output_item.done":
            done.append({"class":type(event).__name__,"sequence":event.sequence_number,
                         "index":event.output_index,"item":item_projection(event.item)})
        # Caller must separately audit other event types and raw deltas.
    return {"lifecycle":life,"item_done":done,"terminal_items":terminal}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path);p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:
        raw,approved=read(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:raise ValueError("approval pin mismatch")
        _,observed=read(a.observed)
        result=assess(approved,observed)
    except (OSError,ValueError,TypeError,RecursionError,KeyError,UnicodeError):
        p.exit(2,"unavailable: invalid or unsupported item projection\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matches"])


if __name__=="__main__":raise SystemExit(main())
