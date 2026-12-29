"""In-process MockTransport; no real endpoint requests or credentials."""
import asyncio
import importlib.metadata
import json
import os
from pathlib import Path
import sys

# Mock-only process: do not inherit proxy or tracing config.
for name in ("ALL_PROXY","HTTPS_PROXY","HTTP_PROXY","all_proxy","https_proxy","http_proxy",
             "OPENAI_API_KEY","OPENAI_AGENTS_TRACING_API_KEY"):
    os.environ.pop(name,None)
os.environ["OPENAI_AGENTS_DISABLE_TRACING"]="1"
import httpx2
from openai import AsyncOpenAI,DefaultAsyncHttpxClient
from agents import Agent,ModelSettings,OpenAIChatCompletionsModel,Runner,set_tracing_disabled
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from endpoint_completion_receipt import review,sha
set_tracing_disabled(True)

def enc(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()

async def scenario(host,complete,mode):
    captured=[]
    def answer(request):
        body=json.loads(request.content)
        chunk=dict(id="c1",object="chat.completion.chunk",created=1,model=body["model"],
                   choices=[dict(index=0,delta=dict(role="assistant",content="Fictional."),finish_reason=None)])
        chunks=[chunk]
        if complete:
            chunks += [dict(chunk,choices=[dict(index=0,delta={},finish_reason="stop")]),
                       dict(chunk,choices=[],usage=dict(prompt_tokens=2,completion_tokens=1,total_tokens=3))]
        wire=("".join("data: "+json.dumps(c)+"\n\n" for c in chunks)+("data: [DONE]\n\n" if complete else "")).encode()
        captured.append((str(request.url),{k:v for k,v in body.items() if k in ("max_tokens","max_completion_tokens","stream_options","store","stream")},
                         "prompt_cache_key" in body,wire))
        return httpx2.Response(200,headers={"content-type":"text/event-stream"},content=wire)
    async with AsyncOpenAI(api_key="fictional",base_url=f"https://{host}/v1",
                           http_client=DefaultAsyncHttpxClient(transport=httpx2.MockTransport(answer)),max_retries=0) as client:
        settings=(ModelSettings(store=False,include_usage=True,extra_args={"max_completion_tokens":256})
                  if mode=="explicit_wire" else ModelSettings(max_tokens=256,store=False if mode=="explicit_store" else None))
        result=Runner.run_streamed(Agent(name="a",model=OpenAIChatCompletionsModel("o4-mini",client),model_settings=settings),"Fictional")
        try:
            async for _ in result.stream_events():pass
            outcome="final"
        except Exception as exc:outcome=type(exc).__name__
    if len(captured)!=1:raise ValueError("expected one mock request")
    url,fields,cache,wire=captured[0]
    # Parse only this deliberately simple mock's single-line data frames;
    # no claim this is a general-purpose SSE parser.
    reasons=[];done=False;usage=False
    for line in wire.splitlines():
        if not line.startswith(b"data: "):continue
        payload=line[6:]
        if payload==b"[DONE]":done=True;continue
        chunk=json.loads(payload)
        for choice in chunk["choices"]:
            if choice["finish_reason"] is not None:
                reasons.append({"index":choice["index"],"reason":choice["finish_reason"]})
        usage|=chunk.get("usage") is not None
    approved=enc({"url":f"https://{host}/v1/chat/completions","max_completion_tokens":256,
                  "store_policy":"explicit_false","cache_key_policy":"either"})
    obs={"url":url,"request_fields":fields,"cache_key_present":cache,
         "terminal":{"finish_reasons":reasons,"done":done,"usage_seen":usage},"sdk_final":outcome=="final"}
    r=review(approved,enc(obs),sha(approved))
    return {"host":host,"complete_fixture":complete,"mode":mode,"sdk_outcome":outcome,"observed":obs,
            "request_matched":r["request_matched"],"request_differences":r["request_differences"],
            "completion_ready":r["completion_ready"],"sdk_final_without_required_terminal":r["sdk_final_without_required_terminal"]}

async def main():
    rows=[]
    for host in ("api.openai.com","eu.api.openai.com","example.invalid"):
        for complete in (False,True):
            for mode in ("default","explicit_store","explicit_wire"):
                rows.append(await scenario(host,complete,mode))
    return {"agents":importlib.metadata.version("openai-agents"),"openai":importlib.metadata.version("openai"),
            "cases":len(rows),"rows":rows}

if __name__=="__main__":print(json.dumps(asyncio.run(main()),sort_keys=True,indent=2))
