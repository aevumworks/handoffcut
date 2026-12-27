"""Native public OpenAI SDK stream with interleaved fictional tool-call owners."""
import copy
import hashlib
import json
from pathlib import Path
import sys

import httpx2
import openai

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tool_owner_receipt import digest,review


def delta(choice,tool,call_id,name,fragment):
    f={"arguments":fragment}
    if name is not None:f["name"]=name
    call={"index":tool,"function":f}
    if call_id is not None:call.update(id=call_id,type="function")
    return {"index":choice,"delta":{"tool_calls":[call]},"finish_reason":None}


def end(choice,reason="tool_calls"):
    return {"index":choice,"delta":{},"finish_reason":reason}


def body(events):
    return b"".join(("data: "+json.dumps({"id":"chatcmpl-fixture","object":"chat.completion.chunk",
                "created":1,"model":"fixture","choices":[event]},ensure_ascii=False)+"\n\n").encode()
                for event in events)+b"data: [DONE]\n\n"


def cases():
    a='{"id":1,"text":"图"}';b='{"id":2,"text":"😀"}'
    plan={"choices":[0,1],"calls":[
        {"choice":0,"tool":0,"id":"call_a","name":"query","arguments_sha256":digest(a)},
        {"choice":1,"tool":0,"id":"call_b","name":"query","arguments_sha256":digest(b)}]}
    base=[delta(0,0,"call_a","query",a[:9]),delta(1,0,"call_b","query",b[:9]),
          delta(0,0,None,None,a[9:]),delta(1,0,None,None,b[9:]),end(0),end(1)]
    swapped=copy.deepcopy(base)
    for e in swapped:e["index"]=1-e["index"]
    absent=copy.deepcopy(base);absent.pop()
    late=copy.deepcopy(base);late.insert(-1,delta(0,0,None,None," "))
    no_start=copy.deepcopy(base);del no_start[0]["delta"]["tool_calls"][0]["id"]
    duplicate=copy.deepcopy(base);duplicate[1]["delta"]["tool_calls"][0]["id"]="call_a"
    return plan,{"approved":base,"swapped_owners":swapped,"missing_finish":absent,
                 "post_finish_fragment":late,"missing_identity":no_start,"duplicate_id":duplicate}


class Stream(httpx2.SyncByteStream):
    def __init__(self,parts):self.parts=parts
    def __iter__(self):yield from self.parts


def observe(parts):
    def handle(req):
        assert req.url.host=="fixture.invalid" and req.url.path=="/v1/chat/completions"
        assert json.loads(req.content)["n"]==2
        return httpx2.Response(200,headers={"content-type":"text/event-stream"},stream=Stream(parts))
    events=[]
    with httpx2.Client(transport=httpx2.MockTransport(handle),trust_env=False) as http:
        with openai.OpenAI(api_key="fictional-offline",base_url="https://fixture.invalid/v1",
                           http_client=http,max_retries=0) as client:
            with client.chat.completions.create(model="fixture",messages=[{"role":"user","content":"fixture"}],
                                               n=2,stream=True) as stream:
                for chunk in stream:
                    for c in chunk.choices:
                        for t in c.delta.tool_calls or []:
                            events.append({"kind":"delta","choice":c.index,"tool":t.index,"id":t.id,
                                           "name":t.function.name,"fragment":t.function.arguments or ""})
                        if c.finish_reason is not None:
                            events.append({"kind":"finish","choice":c.index,"reason":c.finish_reason})
    return events


def replay():
    plan,fixtures=cases();results={}
    for name,events in fixtures.items():
        data=body(events)
        layouts=[[data],[data[:8],data[8:177],data[177:]],[data[i:i+1] for i in range(len(data))]]
        projections=[observe(p) for p in layouts]
        assert projections[0]==projections[1]==projections[2]
        # Ignore choice owners only; retain every other observed delta and finish.
        projection=projections[0]
        unscoped=[{k:v for k,v in e.items() if k!="choice"} for e in projection]
        results[name]={"receipt":review(plan,projection),"unscoped_sha256":digest(json.dumps(unscoped,sort_keys=True)),
                       "terminal_choices":sorted(e["choice"] for e in projection if e["kind"]=="finish"),
                       "sdk_streams":len(layouts)}
    assert results["approved"]["unscoped_sha256"]==results["swapped_owners"]["unscoped_sha256"]
    assert results["approved"]["terminal_choices"]==results["swapped_owners"]["terminal_choices"]
    return {"openai":openai.__version__,"httpx2":httpx2.__version__,"cases":results}


if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
