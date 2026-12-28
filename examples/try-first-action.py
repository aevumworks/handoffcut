"""Independent fictional first-action CLI verdicts, no SDK or API."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
def encode(value):return json.dumps(value,separators=(",",":")).encode("utf-8")
def run():
    raw='{"color":"blue","count":1}'
    ids=dict(operation_id="op",request_id="first",call_id="call",tool_name="draft")
    contract=encode(dict(schema="handoffcut.first-action.v1",user_messages=["red","blue"],arguments_sha256=hashlib.sha256(raw.encode()).hexdigest(),**ids))
    pin=hashlib.sha256(contract).hexdigest()
    b=dict(user_messages=["red","blue"],arguments=raw,capture_complete=True,**ids)
    cases=[
        ("exact",{},pin,0),("late_correction",{"user_messages":["red"]},pin,1),
        ("duplicate_correction",{"user_messages":["red","blue","blue"]},pin,1),
        ("wrong_argument",{"arguments":'{"color":"red","count":1}'},pin,1),
        ("wrong_type",{"arguments":'{"color":"blue","count":true}'},pin,1),
        ("reformatted_arguments",{"arguments":'{"count":1,"color":"blue"}'},pin,1),
        ("wrong_request",{"request_id":"later"},pin,1),("wrong_call",{"call_id":"another"},pin,1),
        ("wrong_tool",{"tool_name":"other"},pin,1),("capture_incomplete",{"capture_complete":False},pin,1),
        ("wrong_pin",{},"0"*64,2),("duplicate_argument_key",{"arguments":'{"count":2,"count":1}'},pin,2),
    ]
    rows=[]
    with TemporaryDirectory() as d:
        d=Path(d);a=d/"approved.json";a.write_bytes(contract)
        for name,changes,expected_pin,expected in cases:
            o=d/(name+".json");original=encode(dict(b,**changes));o.write_bytes(original)
            p=subprocess.run([sys.executable,"-S","-B",str(ROOT/"first_action_receipt.py"),str(a),str(o),"--require-contract-sha256",expected_pin],capture_output=True,timeout=10)
            if p.returncode!=expected or o.read_bytes()!=original or a.read_bytes()!=contract:raise RuntimeError(name)
            r=json.loads(p.stdout) if expected<2 else None
            if r is not None and (r["dispatch_authorized"] or r["replay_authorized"]):raise RuntimeError(name)
            rows.append({"case":name,"exit":p.returncode,"matches":None if r is None else r["matches"]})
    return {"cases":rows,"inputs_unchanged":True,"dispatch_authorized":False,"provider_calls":0}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
