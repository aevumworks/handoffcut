"""Offline review of a captured structured result against independently pinned ownership.

This reads ordinary JSON; it does not install the SDK, execute tools, or
certify that the capture came from a server. Outputs no message text or parsed values.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from types import SimpleNamespace as Obj
from final_phase_receipt import select_final
from response_format_receipt import canonical, unique, reject_constant

LIMIT=2*1024*1024

def read(path):
    with Path(path).open("rb") as f:raw=f.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError("capture byte budget")
    return raw

def sha(raw):return hashlib.sha256(raw).hexdigest()

def load(raw):
    if len(raw)>LIMIT:raise ValueError("capture byte budget")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=reject_constant)

def require(obj,keys):
    if type(obj) is not dict or set(obj)!=set(keys):raise ValueError("unexpected capture fields")

def identity(x):
    if type(x) is not str or not x or len(x)>1024:raise ValueError("invalid identity")
    return x

def project(c):
    require(c,("schema","response_id","status","wire_format","messages"))
    if c["schema"]!="final-phase-capture-v1" or type(c["status"]) is not str:
        raise ValueError("invalid capture schema")
    if type(c["messages"]) is not list or len(c["messages"])>1024:
        raise ValueError("message roster budget")
    messages=[]
    for item in c["messages"]:
        require(item,("id","type","phase","status","role","content"))
        if item["type"]!="message" or type(item["content"]) is not list or len(item["content"])>1024:
            raise ValueError("only captured message output supported")
        if item["phase"] is not None and type(item["phase"]) is not str:
            raise ValueError("invalid phase field")
        if any(type(item[k]) is not str for k in ("role","status")):raise ValueError("invalid message status")
        parts=[]
        for p in item["content"]:
            require(p,("type","text","parsed"))
            if p["type"]!="output_text" or type(p["text"]) is not str or len(p["text"].encode("utf-8"))>1024*1024:
                raise ValueError("only bounded output text supported")
            if p["parsed"] is not None and type(p["parsed"]) is not dict:
                raise ValueError("only literal parsed objects supported")
            canonical(p["parsed"])
            parts.append(Obj(type=p["type"],text=p["text"],parsed=(
                None if p["parsed"] is None else Obj(model_dump=lambda d=p["parsed"],**kw:d))))
        messages.append(Obj(type=item["type"],id=identity(item["id"]),phase=item["phase"],
                            role=item["role"],status=item["status"],content=parts))
    return Obj(id=identity(c["response_id"]),status=c["status"],output=messages)

def review_capture(plan_raw,required_plan_hash,capture_raw,required_capture_hash):
    for raw,pin in ((plan_raw,required_plan_hash),(capture_raw,required_capture_hash)):
        if not re.fullmatch("[0-9a-f]{64}",pin) or sha(raw)!=pin:
            raise ValueError("independent pin mismatch")
    plan,capture=load(plan_raw),load(capture_raw)
    require(plan,("schema","response_id","message_id","approved_format"))
    if plan["schema"]!="final-phase-plan-v1" or type(plan["approved_format"]) is not dict or plan["approved_format"].get("type")!="json_schema":
        raise ValueError("invalid approval format")
    identity(plan["response_id"]);identity(plan["message_id"])
    canonical(plan["approved_format"])
    canonical(capture.get("wire_format") if type(capture) is dict else None)
    response=project(capture)
    report={"plan_sha256":required_plan_hash,"capture_sha256":required_capture_hash,"matches":False}
    if response.id!=plan["response_id"]:
        return {**report,"reason":"wrong_response_identity"}
    try:
        selected=select_final(response,plan["approved_format"],capture["wire_format"])
    except (ValueError,TypeError,RecursionError,UnicodeError):
        return {**report,"reason":"final_contract_mismatch"}
    if selected["message_id"]!=plan["message_id"]:
        return {**report,"reason":"wrong_final_owner"}
    return {**report,"matches":True,"reason":"match","text_sha256":selected["text_sha256"]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan",type=Path);parser.add_argument("capture",type=Path)
    parser.add_argument("--require-plan-sha256",required=True)
    parser.add_argument("--require-capture-sha256",required=True)
    args=parser.parse_args()
    try:
        result=review_capture(read(args.plan),args.require_plan_sha256,read(args.capture),args.require_capture_sha256)
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError):
        print(json.dumps({"matches":False,"reason":"invalid_or_unapproved_capture"}))
        return 2
    print(json.dumps(result,sort_keys=True))
    return int(not result["matches"])
if __name__=="__main__":raise SystemExit(main())
