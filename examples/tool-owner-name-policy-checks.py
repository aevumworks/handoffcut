"""Actual Python raw SSE plus independent owner/name/terminal receipt."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import httpx2
import openai

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tool_owner_receipt import digest,review

PAYLOAD='{"city":"SF"}'


def observe(parts):
    def delta(c,name,i):
        return {"index":c,"finish_reason":None,"delta":{
            **({"role":"assistant"} if i==0 else {}),
            "tool_calls":[{"index":0,**({"id":"call_"+str(c),"type":"function"} if i==0 else {}),
                           "function":{"name":name,"arguments":PAYLOAD if i==0 else ""}}]}}
    events=[delta(0,parts[0],0),delta(1,"get_time",0)]
    events.extend(delta(0,p,i+1) for i,p in enumerate(parts[1:]))
    events.extend({"index":i,"finish_reason":"tool_calls","delta":{}} for i in (1,0))
    wire="".join("data: "+json.dumps({"id":"fixture-chat","object":"chat.completion.chunk",
                 "created":1,"model":"fixture","choices":[event]})+"\n\n" for event in events)+"data: [DONE]\n\n"
    def handle(req):
        assert req.url.host=="fixture.invalid" and req.url.path=="/v1/chat/completions"
        return httpx2.Response(200,text=wire,headers={"content-type":"text/event-stream"})
    projected=[]
    with httpx2.Client(transport=httpx2.MockTransport(handle),trust_env=False) as http:
        with openai.OpenAI(api_key="fictional-offline",base_url="https://fixture.invalid/v1",http_client=http,max_retries=0) as client:
            with client.chat.completions.create(model="fixture",messages=[{"role":"user","content":"fixture"}],n=2,stream=True) as stream:
                for chunk in stream:
                    for c in chunk.choices:
                        for t in c.delta.tool_calls or []:
                            projected.append({"kind":"delta","choice":c.index,"tool":t.index,
                                              "id":t.id,"name":t.function.name,"fragment":t.function.arguments or ""})
                        if c.finish_reason is not None:projected.append({"kind":"finish","choice":c.index,"reason":c.finish_reason})
    return projected


def replay():
    fixtures=json.loads((ROOT/"examples/openai-tool-name-observed.json").read_text(encoding="utf8"))["results"]
    results=[]
    with TemporaryDirectory() as tmp:
        root=Path(tmp);approved=root/"approved.json";trace=root/"trace.json"
        for fixture in fixtures:
            p={"choices":[0,1],"calls":[
                {"choice":0,"tool":0,"id":"call_0","name":fixture["approved"],
                 "name_policy":fixture["policy"],"arguments_sha256":digest(PAYLOAD)},
                {"choice":1,"tool":0,"id":"call_1","name":"get_time","arguments_sha256":digest(PAYLOAD)}]}
            events=observe(fixture["raw"]["parts"])
            original=copy.deepcopy(p);del original["calls"][0]["name_policy"]
            expected=fixture["raw"]["approvedMatch"]
            explicit=review(p,events);legacy=review(original,events)
            assert explicit["matched"]==expected
            assert legacy["matched"]==(fixture["fixture"]=="single")
            for plan,observation,status in [(p,events,int(not expected)),(original,events,int(not legacy["matched"]))]:
                approved.write_text(json.dumps(plan),encoding="utf8")
                trace.write_text(json.dumps(observation),encoding="utf8")
                pin=hashlib.sha256(approved.read_bytes()).hexdigest()
                cmd=[sys.executable,str(ROOT/"tool_owner_receipt.py"),str(approved),str(trace),
                     "--require-plan-sha256",pin]
                r=subprocess.run(cmd,capture_output=True,timeout=15)
                assert r.returncode==status,r.stderr
                assert json.loads(r.stdout)=={**review(plan,observation),"plan_sha256":pin}
            results.append({"fixture":fixture["fixture"],"explicit_matched":explicit["matched"],
                            "legacy_matched":legacy["matched"]})
        # Deliberate controls across an otherwise valid split name.
        p={"choices":[0,1],"calls":[
            {"choice":0,"tool":0,"id":"call_0","name":"get_weather","name_policy":"append","arguments_sha256":digest(PAYLOAD)},
            {"choice":1,"tool":0,"id":"call_1","name":"get_time","arguments_sha256":digest(PAYLOAD)}]}
        e=observe(["get_","weather"])
        changes={}
        x=copy.deepcopy(e);x[2]["id"]="call_0";changes["repeated_id"]=x
        x=copy.deepcopy(e);x[2]["choice"]=1;changes["wrong_owner"]=x
        x=copy.deepcopy(e);x[0]["fragment"]="{}";changes["wrong_arguments"]=x
        changes["missing_terminal"]=e[:-1]
        for name,events in changes.items():
            assert not review(p,events)["matched"],name
        for policy in ("guess","",None,[]):
            x=copy.deepcopy(p);x["calls"][0]["name_policy"]=policy
            try:review(x,e)
            except ValueError:pass
            else:raise AssertionError("unknown policy accepted")
        approved.write_text(json.dumps(p),encoding="utf8")
        trace.write_text(json.dumps(e),encoding="utf8")
        pin=hashlib.sha256(approved.read_bytes()).hexdigest()
        assert subprocess.run([sys.executable,str(ROOT/"tool_owner_receipt.py"),str(approved),str(trace),
                               "--require-plan-sha256","0"*64],capture_output=True,timeout=15).returncode==2
        assert subprocess.run([sys.executable,str(ROOT/"tool_owner_receipt.py"),str(approved),str(trace),
                               "--require-plan-sha256",pin],capture_output=True,timeout=15).returncode==0
    return {"fixtures":results,"refused_controls":sorted(changes),"unknown_policy_refused":4,
            "mismatched_plan_pin_refused":True,"cli_calls":14}


if __name__=="__main__":print(json.dumps(replay(),indent=2))
