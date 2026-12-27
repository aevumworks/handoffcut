"""Run three real Responses receipt CLIs on fictional, temporary observations."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]


def sha(s):
    return hashlib.sha256(s.encode("utf8")).hexdigest()


def fixture():
    life=[{"type":"response.created","class":"ResponseCreatedEvent","sequence":0,
           "response_class":"Response","response_id":"fictional","status":"in_progress"},
          {"type":"response.completed","class":"ResponseCompletedEvent","sequence":9,
           "response_class":"Response","response_id":"fictional","status":"completed"}]
    text={"type":"message","class":"ResponseOutputMessage","id":"message","status":"completed","phase":None,
          "text_sha256":[sha("甲🌍")]}
    call={"type":"function_call","class":"ResponseFunctionToolCall","id":"call","status":"completed",
          "call_id":"owner","name":"demo_lookup","arguments_sha256":sha('{"x":"乙"}')}
    output={"lifecycle":life,"item_done":[
        {"class":"ResponseOutputItemDoneEvent","sequence":7,"index":0,"item":copy.deepcopy(text)},
        {"class":"ResponseOutputItemDoneEvent","sequence":8,"index":1,"item":copy.deepcopy(call)}],
        "terminal_items":[text,call]}
    fragments=[
        {"type":"response.output_text.delta","class":"ResponseTextDeltaEvent","sequence":1,"index":0,"content":0,"item_id":"message","value":"甲"},
        {"type":"response.function_call_arguments.delta","class":"ResponseFunctionCallArgumentsDeltaEvent","sequence":2,"index":1,"content":None,"item_id":"call","value":'{"x":'},
        {"type":"response.output_text.delta","class":"ResponseTextDeltaEvent","sequence":3,"index":0,"content":0,"item_id":"message","value":"🌍"},
        {"type":"response.function_call_arguments.delta","class":"ResponseFunctionCallArgumentsDeltaEvent","sequence":4,"index":1,"content":None,"item_id":"call","value":'"乙"}'},
        {"type":"response.output_text.done","class":"ResponseTextDoneEvent","sequence":5,"index":0,"content":0,"item_id":"message","value":"甲🌍"},
        {"type":"response.function_call_arguments.done","class":"ResponseFunctionCallArgumentsDoneEvent","sequence":6,"index":1,"content":None,"item_id":"call","value":'{"x":"乙"}'}]
    return {"output":output,"fragments":fragments}


def trial():
    original=fixture()
    cases=[("all_match",original,[0,0,0])]
    wrong=copy.deepcopy(original);wrong["output"]["lifecycle"][1]["response_id"]="other"
    cases.append(("wrong_response_id",wrong,[1,1,1]))
    wrong=copy.deepcopy(original);wrong["output"]["terminal_items"][1]["arguments_sha256"]=sha('{"x":"changed"}')
    cases.append(("changed_terminal_arguments",wrong,[0,1,1]))
    wrong=copy.deepcopy(original);wrong["fragments"].pop(2)
    cases.append(("lost_live_text",wrong,[0,0,1]))
    wrong=copy.deepcopy(original);wrong["fragments"][1]["item_id"]="message"
    cases.append(("wrong_live_owner",wrong,[0,0,1]))
    wrong=copy.deepcopy(original);wrong["fragments"].pop()
    cases.append(("missing_slot_done",wrong,[0,0,1]))
    result={}
    with TemporaryDirectory(prefix="responses-trial-") as tmp:
        root=Path(tmp);approval=root/"approved.json";obs=root/"observation.json"
        approval.write_bytes(b'{"response_id":"fictional"}')
        pin=hashlib.sha256(approval.read_bytes()).hexdigest()
        for name,history,codes in cases:
            views=(history["output"]["lifecycle"],history["output"],history)
            row={}
            for label,module,view,expected in zip(("lifecycle","output","fragments"),
                ("responses_lifecycle_receipt.py","responses_output_receipt.py","responses_delta_receipt.py"),views,codes):
                obs.write_text(json.dumps(view,ensure_ascii=False),encoding="utf8")
                cmd=[sys.executable,"-S","-B",str(ROOT/module),str(approval),str(obs),"--require-approved-sha256",pin]
                p=subprocess.run(cmd,capture_output=True,timeout=20)
                if p.returncode!=expected:raise RuntimeError((name,label,p.stderr))
                report=json.loads(p.stdout)
                if report["matches"]!=(expected==0) or report["settlement_proven"] or report.get("dispatch_authorized",False):
                    raise RuntimeError("incorrect scoped receipt")
                row[label]=p.returncode
            result[name]=row
        cmd[-1]="0"*64
        wrong_pin=subprocess.run(cmd,capture_output=True,timeout=20).returncode
        if wrong_pin!=2:raise RuntimeError("wrong approval accepted")
    return {"cases":result,"wrong_pin_exit":wrong_pin,"actual_cli_invocations":19,
            "network_requests":0,"dispatch_authorized":False,"settlement_proven":False}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--json",action="store_true");p.parse_args()
    print(json.dumps(trial(),sort_keys=True,indent=2))
