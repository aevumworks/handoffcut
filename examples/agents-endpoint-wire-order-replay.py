"""Actual Agents SDK on fictional in-process SSE order controls."""
import asyncio
import importlib.metadata
import json
import os
from pathlib import Path
import sys
for name in ("ALL_PROXY","HTTPS_PROXY","HTTP_PROXY","all_proxy","https_proxy","http_proxy",
             "OPENAI_API_KEY","OPENAI_AGENTS_TRACING_API_KEY"):
    os.environ.pop(name,None)
os.environ["OPENAI_AGENTS_DISABLE_TRACING"]="1"
import httpx2
from openai import AsyncOpenAI,DefaultAsyncHttpxClient
from agents import Agent,ModelSettings,OpenAIChatCompletionsModel,Runner,set_tracing_disabled
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from endpoint_completion_receipt import review,review_wire,wire_summary,sha
set_tracing_disabled(True)

def enc(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()

def fixtures(model):
    root=dict(id="fictional-c1",object="chat.completion.chunk",created=1,model=model)
    def choice(delta,reason=None,**kw):
        return dict(root,choices=[dict(index=0,delta=delta,finish_reason=reason)],**kw)
    text=choice(dict(role="assistant",content="Fictional 中文."))
    stop=choice({},"stop")
    usage=dict(root,choices=[],usage=dict(prompt_tokens=2,completion_tokens=1,total_tokens=3))
    bad_id=dict(stop,id="fictional-c2")
    late=choice({"content":"late"})
    done="[DONE]"
    cases={"valid":[text,stop,usage,done],
           "no_usage":[text,stop,done],
           "usage_before_finish":[text,usage,stop,done],
           "done_before_stop":[text,done,stop,usage],
           "frame_after_done":[text,stop,usage,done,late],
           "duplicate_stop":[text,stop,stop,usage,done],
           "delta_after_finish":[text,stop,late,usage,done],
           "response_id_changed":[text,bad_id,usage,done],
           "duplicate_usage":[text,stop,usage,usage,done],
           "no_done":[text,stop,usage],
           "partial_done":[text,stop,usage,done]}
    def serialize(name,events):
        result=b"".join(b"data: "+(e.encode() if type(e) is str else enc(e))+b"\n\n" for e in events)
        return result[:-1] if name=="partial_done" else result
    return {name:serialize(name,events) for name,events in cases.items()}

async def scenario(host,name,wire):
    captured=[]
    def answer(request):
        body=json.loads(request.content)
        captured.append((str(request.url),{k:v for k,v in body.items() if k in ("max_tokens","max_completion_tokens","stream_options","store","stream")},
                        "prompt_cache_key" in body,wire))
        return httpx2.Response(200,headers={"content-type":"text/event-stream"},content=wire)
    async with AsyncOpenAI(api_key="fictional",base_url=f"https://{host}/v1",
            http_client=DefaultAsyncHttpxClient(transport=httpx2.MockTransport(answer)),max_retries=0) as client:
        result=Runner.run_streamed(Agent(name="a",model=OpenAIChatCompletionsModel("o4-mini",client),
            model_settings=ModelSettings(store=False,include_usage=True,extra_args={"max_completion_tokens":256})),"Fictional")
        try:
            async for _ in result.stream_events():pass
            outcome="final"
        except Exception as exc:outcome=type(exc).__name__
    if len(captured)!=1:raise ValueError("expected one mock request")
    url,fields,cache,received=captured[0]
    plan=enc({"url":f"https://{host}/v1/chat/completions","max_completion_tokens":256,
              "store_policy":"explicit_false","cache_key_policy":"either"})
    summary,_=wire_summary(received)
    observed=enc({"url":url,"request_fields":fields,"cache_key_present":cache,"terminal":summary,"sdk_final":outcome=="final"})
    projected=review(plan,observed,sha(plan))
    strict=review_wire(plan,observed,sha(plan),received,sha(received))
    if not projected["request_matched"] or strict["wire_qualified"]!=(name=="valid") or (name=="valid" and not strict["completion_ready"]):
        raise ValueError("unexpected mock receipt behavior")
    return {"host":host,"case":name,"sdk_outcome":outcome,"projected_ready":projected["completion_ready"],
            "wire_ready":strict["completion_ready"],"wire_errors":strict["wire_errors"],"wire_sha256":strict["wire_sha256"]}

async def main():
    rows=[]
    for host in ("api.openai.com","eu.api.openai.com"):
        for name,wire in fixtures("o4-mini").items():rows.append(await scenario(host,name,wire))
    return {"agents":importlib.metadata.version("openai-agents"),"openai":importlib.metadata.version("openai"),
            "cases":len(rows),"rows":rows}

if __name__=="__main__":print(json.dumps(asyncio.run(main()),sort_keys=True,indent=2))
