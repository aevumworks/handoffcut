"""Actual SDK item.done vs completed output snapshots; fictional mock streams."""
import asyncio
import copy
import json
from pathlib import Path
import sys
import openai,httpx2
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from responses_output_receipt import assess,observe

MESSAGE={"id":"message-fixture","type":"message","role":"assistant","status":"completed",
         "content":[{"type":"output_text","text":"你好🌍","annotations":[]}]}
CALL={"id":"call-fixture","type":"function_call","call_id":"operation-fixture","name":"lookup",
      "arguments":'{"text":"甲"}',"status":"completed"}

def response(status,items):
    return {"id":"fixture","object":"response","created_at":0,"model":"fixture","output":items,
            "status":status,"parallel_tool_calls":True,"tool_choice":"auto","tools":[]}

def history(name):
    done=[copy.deepcopy(MESSAGE),copy.deepcopy(CALL)]
    final=copy.deepcopy(done)
    if name=="missing":final.pop()
    if name=="reordered":final.reverse()
    if name=="changed_text":final[0]["content"][0]["text"]="不同"
    if name=="changed_call":final[1]["call_id"]="other-operation"
    if name=="changed_arguments":final[1]["arguments"]='{"text":"乙"}'
    if name=="incomplete":final[1]["status"]="incomplete"
    if name=="missing_done":done.pop()
    events=[{"type":"response.created","sequence_number":0,"response":response("in_progress",[])}]
    events.extend({"type":"response.output_item.done","sequence_number":i+1,"output_index":i,"item":item}
                  for i,item in enumerate(done))
    events.append({"type":"response.completed","sequence_number":3,"response":response("completed",final)})
    return "".join("event: "+e["type"]+"\ndata: "+json.dumps(e,ensure_ascii=False)+"\n\n" for e in events).encode("utf8")

def report(events):
    observation=observe(events)
    return {"typed_complete":type(events[-1]).__name__=="ResponseCompletedEvent",
            "receipt":assess({"response_id":"fixture"},observation)}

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
    for name in ("good","missing","reordered","changed_text","changed_call","changed_arguments","incomplete","missing_done"):
        raw=history(name);s=sync(raw);a=await asynchronous(raw)
        if s!=a or not s["typed_complete"] or not s["receipt"]["lifecycle_matches"] or s["receipt"]["matches"]!=(name=="good"):
            raise RuntimeError("native output view disagreement")
        results[name]=s
    print(json.dumps({"sync_async_invocations":16,"cases":results},sort_keys=True,indent=2))

if __name__=="__main__":asyncio.run(main())
