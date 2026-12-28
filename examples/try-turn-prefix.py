"""Run the exact two-request conversation receipt on invented data, no SDK."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]


def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":")).encode("utf8")


def run():
    initial=[{"role":"user","parts":[{"text":"first"}]},
             {"role":"model","parts":[{"text":"middle"}]},
             {"role":"user","parts":[{"text":"second"}]}]
    tail=[{"role":"model","parts":[{"functionCall":{"name":"lookup","args":{"enabled":True}}}]},
          {"role":"user","parts":[{"functionResponse":{"name":"lookup","response":{"status":"ok"}}}]}]
    approved=encode({"schema":"handoffcut.turn-prefix.v1","initial":initial,"continuation":tail})
    pin=hashlib.sha256(approved).hexdigest()
    merged=[initial[1],{"role":"user","parts":[*initial[0]["parts"],*initial[2]["parts"]]}]
    reordered=[initial[2],initial[1],initial[0]]
    wrong_args=copy.deepcopy(initial+tail)
    wrong_args[3]["parts"][0]["functionCall"]["args"]["enabled"]=1
    wrong_result=copy.deepcopy(initial+tail)
    wrong_result[4]["parts"][0]["functionResponse"]["response"]["status"]="other"
    exact=encode({"requests":[initial,initial+tail]})
    def observation(first,follow):
        return encode({"requests":[first,follow]})
    cases=[
        ("exact",exact,0,pin,True,True),
        ("object_key_order",observation([dict(reversed(list(t.items()))) for t in initial],
                                       [dict(reversed(list(t.items()))) for t in initial+tail]),0,pin,True,True),
        ("merged_turns",observation(initial,merged+tail),1,pin,True,False),
        ("reordered_turns",observation(initial,reordered+tail),1,pin,True,False),
        ("wrong_tool_arg_type",observation(initial,wrong_args),1,pin,True,False),
        ("wrong_tool_result",observation(initial,wrong_result),1,pin,True,False),
        ("missing_tool_result",observation(initial,initial+tail[:1]),1,pin,True,False),
        ("wrong_initial",observation(reordered,initial+tail),1,pin,False,True),
        ("wrong_pin",exact,2,"0"*64,None,None),
        ("duplicate_json_member",b'{"requests":[],"requests":[]}',2,pin,None,None),
    ]
    rows=[]
    with TemporaryDirectory(prefix="turn-prefix-trial-") as tmp:
        root=Path(tmp)
        a=root/"approved.json";a.write_bytes(approved)
        for i,(name,raw,expected,required,first,followup) in enumerate(cases):
            b=root/f"observation-{i}.json";b.write_bytes(raw)
            p=subprocess.run([sys.executable,"-S","-B",str(ROOT/"turn_prefix_receipt.py"),
                str(a),str(b),"--require-contract-sha256",required],capture_output=True,timeout=15)
            if p.returncode!=expected:raise RuntimeError(f"unexpected verdict: {name}")
            if expected!=2:
                report=json.loads(p.stdout)
                if report["first"]["matched"]!=first or report["continuation"]["matched"]!=followup:
                    raise RuntimeError(f"unexpected request verdict: {name}")
            elif p.stdout:raise RuntimeError("invalid input emitted a receipt")
            if a.read_bytes()!=approved or b.read_bytes()!=raw:
                raise RuntimeError("receipt modified inputs")
            rows.append({"case":name,"exit":expected,"first_matches":first,"continuation_matches":followup})
    return {"trial_ok":True,"verdict_count":len(rows),"cases":rows,"fictional_observations":True,
            "live_requests":0,"dispatch_authorized":False,"input_unchanged":True}


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
