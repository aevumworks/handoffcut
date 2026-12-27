"""Actual SDK lifecycle projections on fictional local transports."""
import asyncio
import json
from pathlib import Path
import sys
import openai
import httpx2

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from responses_lifecycle_receipt import assess,project


def response(id,status):
    r={"id":id,"object":"response","created_at":0,"model":"fixture","output":[],
       "parallel_tool_calls":True,"tool_choice":"auto","tools":[]}
    if status is not None:r["status"]=status
    return r


def body(id,status):
    events=[{"type":"response.created","sequence_number":0,"response":response("fixture","in_progress")},
            {"type":"response.completed","sequence_number":1,"response":response(id,status)}]
    return "".join("event: "+e["type"]+"\ndata: "+json.dumps(e)+"\n\n" for e in events).encode()


def report(events):
    obs=[project(e) for e in events]
    result=assess({"response_id":"fixture"},obs)
    return {"observed":obs,"typed_terminal_received":type(events[-1]).__name__=="ResponseCompletedEvent",
            "gate_matches":result["matches"],"errors":result["errors"]}


def sync(raw):
    with openai.OpenAI(api_key="fictional",base_url="http://fixture.invalid/v1",max_retries=0,
           http_client=httpx2.Client(transport=httpx2.MockTransport(lambda r:httpx2.Response(200,
               headers={"content-type":"text/event-stream"},content=raw)))) as client:
        with client.responses.create(model="fixture",input="fictional",stream=True) as stream:
            return report(list(stream))


async def asynchronous(raw):
    async def serve(req):return httpx2.Response(200,headers={"content-type":"text/event-stream"},content=raw)
    async with openai.AsyncOpenAI(api_key="fictional",base_url="http://fixture.invalid/v1",max_retries=0,
           http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(serve))) as client:
        async with await client.responses.create(model="fixture",input="fictional",stream=True) as stream:
            return report([e async for e in stream])


async def main():
    results={}
    for name,id,status in [("complete","fixture","completed"),("wrong_id","other","completed"),
                            ("in_progress","fixture","in_progress"),("absent","fixture",None),
                            ("failed","fixture","failed"),("incomplete","fixture","incomplete")]:
        raw=body(id,status);s=sync(raw);a=await asynchronous(raw)
        if s!=a or not s["typed_terminal_received"] or s["gate_matches"]!=(name=="complete"):
            raise RuntimeError("SDK lifecycle fixture disagreement")
        results[name]=s
    print(json.dumps({"sync_async_invocations":12,"cases":results},sort_keys=True,indent=2))


if __name__=="__main__":asyncio.run(main())
