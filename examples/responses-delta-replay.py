"""Actual Responses SDK delta projections, fictional local sync/async streams."""
import asyncio,copy,json,sys
from pathlib import Path
import openai,httpx2
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from responses_delta_receipt import assess,observe

TEXT="你好🌍";ARGUMENTS='{"text":"甲"}'
MESSAGE={"id":"msg","type":"message","role":"assistant","status":"completed","content":[{"type":"output_text","text":TEXT,"annotations":[]}]}
CALL={"id":"tool","type":"function_call","call_id":"owner","name":"lookup","arguments":ARGUMENTS,"status":"completed"}
def response(status,items):return {"id":"fixture","object":"response","created_at":0,"model":"fixture","output":items,"status":status,"parallel_tool_calls":True,"tool_choice":"auto","tools":[]}
def text(phase,value,seq):
    return {"type":"response.output_text."+phase,"item_id":"msg","output_index":0,"content_index":0,"sequence_number":seq,
            "logprobs":[],("delta" if phase=="delta" else "text"):value}
def args(phase,value,seq):
    return {"type":"response.function_call_arguments."+phase,"item_id":"tool","output_index":1,"sequence_number":seq,
            ("delta" if phase=="delta" else "arguments"):value}

def history(name):
    events=[{"type":"response.created","sequence_number":0,"response":response("in_progress",[])},
            text("delta","你好",1),args("delta",'{"text":',2),text("delta","🌍",3),args("delta",'"甲"}',4),
            text("done",TEXT,5),args("done",ARGUMENTS,6),
            {"type":"response.output_item.done","sequence_number":7,"output_index":0,"item":MESSAGE},
            {"type":"response.output_item.done","sequence_number":8,"output_index":1,"item":CALL},
            {"type":"response.completed","sequence_number":9,"response":response("completed",[MESSAGE,CALL])}]
    if name=="lost_text":events.pop(3)
    if name=="changed_arguments":events[4]["delta"]='"乙"}'
    if name=="wrong_owner":events[2]["item_id"]="msg"
    if name=="swapped_text_slot":events[1]["content_index"]=1
    if name=="wrong_done":events[5]["text"]="错误"
    if name=="missing_done":events.pop(6)
    if name=="late_delta":
        events.insert(6,text("delta","晚",6));events[7]["sequence_number"]=7
        for e in events[8:]:e["sequence_number"]+=1
    if name=="duplicate_sequence":events[4]["sequence_number"]=3
    return "".join("event: "+e["type"]+"\ndata: "+json.dumps(e,ensure_ascii=False)+"\n\n" for e in events).encode()

def report(events):
    return assess({"response_id":"fixture"},observe(events))
def sync(raw):
    with openai.OpenAI(api_key="fictional",base_url="http://fixture.invalid/v1",max_retries=0,http_client=httpx2.Client(transport=httpx2.MockTransport(lambda r:httpx2.Response(200,headers={"content-type":"text/event-stream"},content=raw)))) as client:
        with client.responses.create(model="fixture",input="fictional",stream=True) as stream:return report(list(stream))
async def asynchronous(raw):
    async def serve(req):return httpx2.Response(200,headers={"content-type":"text/event-stream"},content=raw)
    async with openai.AsyncOpenAI(api_key="fictional",base_url="http://fixture.invalid/v1",max_retries=0,http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(serve))) as client:
        async with await client.responses.create(model="fixture",input="fictional",stream=True) as stream:return report([e async for e in stream])
async def main():
    cases={}
    for name in ("good","lost_text","changed_arguments","wrong_owner","swapped_text_slot","wrong_done","missing_done","late_delta","duplicate_sequence"):
        raw=history(name);s=sync(raw);a=await asynchronous(raw)
        if not s["output_matches"] or s!=a or s["matches"]!=(name=="good"):raise RuntimeError((name,s,a))
        cases[name]=s
    print(json.dumps({"sync_async_invocations":18,"cases":cases},sort_keys=True,indent=2))
if __name__=="__main__":asyncio.run(main())
