"""Offline async generate and SSE request capture, no model or network access."""
import asyncio
import json
import httpx
from google import genai
from google.genai import types,_transformers
from gemini_content_boundary import adapt,accept
from gemini_content_wire_replay import CASES,EXPECTED


async def run():
    captures=[]
    fixture={"candidates":[{"content":{"role":"model","parts":[{"text":"fixture"}]},"finishReason":"STOP"}]}
    async def handler(req):
        if req.url.host!="local.invalid":
            raise ValueError("unexpected host")
        captures.append(json.loads(req.content)["contents"])
        if req.url.path.endswith(":streamGenerateContent"):
            return httpx.Response(200,headers={"content-type":"text/event-stream"},
                                  content="data: "+json.dumps(fixture)+"\n\n")
        if req.url.path.endswith(":generateContent"):
            return httpx.Response(200,json=fixture)
        raise ValueError("unexpected endpoint")
    def sync_handler(req):
        raise ValueError("unexpected synchronous transport")
    options=types.HttpOptions(base_url="https://local.invalid",
        httpx_client=httpx.Client(transport=httpx.MockTransport(sync_handler),trust_env=False),
        httpx_async_client=httpx.AsyncClient(transport=httpx.MockTransport(handler),trust_env=False))
    rows=[]
    with genai.Client(api_key="fictional-local-only",http_options=options) as client:
        async with client.aio as ac:
            for i,items in enumerate(CASES):
                for method in ("async","stream"):
                    for route,value in (("typed",adapt(items)),("raw",items),
                          ("helper_raw",_transformers.t_contents(items)),
                          ("helper_typed",_transformers.t_contents(adapt(items)))):
                        before=len(captures)
                        if method=="async":
                            result=await ac.models.generate_content(model="fixture-model",contents=value)
                            text=result.text
                        else:
                            stream=await ac.models.generate_content_stream(model="fixture-model",contents=value)
                            text="".join([chunk.text or "" async for chunk in stream])
                        if text!="fixture" or len(captures)!=before+1:
                            raise ValueError("mock response or request count")
                        matched=accept(EXPECTED[i],captures[-1])["matched"]
                        if matched!=(route!="helper_raw"):
                            raise ValueError(f"unexpected content contract {route}/{method}")
                        rows.append(dict(case=i,method=method,route=route,contents=captures[-1]))
    return dict(version=genai.__version__,cases=rows)


if __name__=="__main__":
    print(json.dumps(asyncio.run(run()),ensure_ascii=True,indent=2))
