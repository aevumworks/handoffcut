"""Compare the actual Python SDK with the pinned Node SDK's fictional fixtures."""
import json
from pathlib import Path

import httpx2
import openai

ROOT=Path(__file__).resolve().parent
PAYLOAD='{"city":"SF"}'


def delta(choice,name,index):
    return {"index":choice,"finish_reason":None,"delta":{
        **({"role":"assistant"} if index==0 else {}),
        "tool_calls":[{"index":0,**({"id":"call_"+str(choice),"type":"function"} if index==0 else {}),
                       "function":{"name":name,"arguments":PAYLOAD if index==0 else ""}}]}}


def replay():
    fixture=json.loads((ROOT/"openai-tool-name-observed.json").read_text(encoding="utf8"))
    results=[]
    for known in fixture["results"]:
        parts=known["raw"]["parts"]
        events=[delta(0,parts[0],0),delta(1,"get_time",0)]
        events.extend(delta(0,p,i+1) for i,p in enumerate(parts[1:]))
        events.extend({"index":i,"finish_reason":"tool_calls","delta":{}} for i in (1,0))
        wire="".join("data: "+json.dumps({"id":"fixture-chat","object":"chat.completion.chunk",
                     "created":1,"model":"fixture","choices":[event]})+"\n\n" for event in events)+"data: [DONE]\n\n"
        def handle(req):
            assert req.url.host=="fixture.invalid" and req.url.path=="/v1/chat/completions"
            return httpx2.Response(200,text=wire,headers={"content-type":"text/event-stream"})
        with httpx2.Client(transport=httpx2.MockTransport(handle),trust_env=False) as http:
            with openai.OpenAI(api_key="fictional-offline",base_url="https://fixture.invalid/v1",http_client=http,max_retries=0) as client:
                with client.chat.completions.stream(model="fixture",messages=[{"role":"user","content":"fixture"}],n=2) as stream:
                    list(stream)
                    final=stream.get_final_completion()
                    names=[c.message.tool_calls[0].function.name for c in final.choices]
                    assert [c.message.tool_calls[0].function.arguments for c in final.choices]==[PAYLOAD,PAYLOAD]
                    assert [c.finish_reason for c in final.choices]==["tool_calls","tool_calls"]
        assert names==["".join(parts),"get_time"]
        results.append({"fixture":known["fixture"],"python_names":names,
                        "node_names":known["helper"]["names"],"approved":known["approved"]})
    return {"version":openai.__version__,"results":results}


if __name__=="__main__":print(json.dumps(replay(),indent=2))
