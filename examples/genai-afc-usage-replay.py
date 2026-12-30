"""Fictional usage metadata across actual SDK AFC calls."""
import asyncio, json, ssl, sys
import httpx2
from google import genai
from google.genai import types

TLS=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
def offline(event,args):
    if event in {"socket.connect","socket.getaddrinfo"}:raise AssertionError("network forbidden")

def fixture_usage(index, equal):
    if equal:index=0
    prompt=100+40*index
    completion=10+3*index
    return {"promptTokenCount":prompt,"candidatesTokenCount":completion,"totalTokenCount":prompt+completion}

async def invoke(hops,scenario,mode,stream,route,repeat,equal):
    wire=[]; delivered=[]; tool_count=0
    def lookup(value:str)->dict:
        """Return fixture echo.

        Args:
          value: Fictional lookup text.
        """
        nonlocal tool_count
        tool_count+=1
        return {"echo":value}
    def recv(req):
        assert req.url.host=="127.0.0.1" and req.url.port==1 and req.method=="POST"
        wire.append(json.loads(req.content))
        i=len(wire)-1
        assert 0<=i<hops
        content={"role":"model","parts":[{"text":"finished"}]} if i==hops-1 else {"role":"model","parts":[{"functionCall":{"name":"lookup","args":{"value":str(i)}}}]}
        data={"candidates":[{"content":content,"finishReason":"STOP"}]}
        usage=fixture_usage(i,equal)
        if (scenario=="missing-first" and i==0) or (scenario=="missing-final" and i==hops-1):
            usage=None
        delivered.append(usage)
        if usage is not None:data["usageMetadata"]=usage
        if stream:
            chunks=[{"usageMetadata":usage},data] if repeat and usage is not None else [data]
            return httpx2.Response(200,headers={"Content-Type":"text/event-stream"},text="".join("data: "+json.dumps(x)+"\n\n" for x in chunks))
        return httpx2.Response(200,json=data)
    async def arecv(req):return recv(req)
    with httpx2.Client(transport=httpx2.MockTransport(recv),trust_env=False,verify=TLS) as s:
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(arecv),trust_env=False,verify=TLS) as a:
            client=genai.Client(api_key="fictional",http_options={"base_url":"http://127.0.0.1:1","httpx_client":s,"httpx_async_client":a})
            try:
                args={"model":"fixture","contents":[types.Content(role="user",parts=[types.Part(text="fictional")])],"config":{"tools":[lookup],"automatic_function_calling":{"maximum_remote_calls":hops}}}
                if route=="chat":
                    chat=(client.aio.chats if mode=="async" else client.chats).create(model="fixture",config=args["config"])
                    if stream:
                        responses=[r async for r in await chat.send_message_stream("fictional")] if mode=="async" else list(chat.send_message_stream("fictional"))
                    else:
                        responses=[await chat.send_message("fictional") if mode=="async" else chat.send_message("fictional")]
                elif stream:
                    responses=[r async for r in await client.aio.models.generate_content_stream(**args)] if mode=="async" else list(client.models.generate_content_stream(**args))
                else:
                    responses=[await client.aio.models.generate_content(**args) if mode=="async" else client.models.generate_content(**args)]
                assert responses[-1].text=="finished"
                public=[r.usage_metadata.total_token_count if r.usage_metadata else None for r in responses]
            finally:await client.aio.aclose(); client.close()
    assert len(wire)==hops and tool_count==hops-1
    expected_total=sum(row["totalTokenCount"] for row in delivered if row is not None) if all(row is not None for row in delivered) else None
    return {"requests":len(wire),"tool_calls":tool_count,"expected_complete_total":expected_total,"delivered_per_hop":[x["totalTokenCount"] if x else None for x in delivered],"public_metadata_totals":public}

async def main():
    sys.addaudithook(offline)
    families={}
    for label,route,repeat,equal in (("models","models",False,False),("chat","chat",False,False),("chat-repeated","chat",True,False),("chat-equal","chat",True,True)):
        cases={}
        for hops in (1,2,3,4):
            for scenario in ("complete","missing-first","missing-final"):
                results={}
                for stream in (False,True):
                    first=await invoke(hops,scenario,"sync",stream,route,repeat,equal)
                    second=await invoke(hops,scenario,"async",stream,route,repeat,equal)
                    assert first==second,(hops,scenario,stream,first,second)
                    delivered=first["delivered_per_hop"]
                    expected_public=([v for item in delivered for v in ([item,item] if repeat and item is not None else [item])]
                                     if stream else [delivered[-1]])
                    assert first["public_metadata_totals"]==expected_public
                    expected_total=(sum(fixture_usage(i,equal)["totalTokenCount"] for i in range(hops))
                                    if scenario=="complete" else None)
                    assert first["expected_complete_total"]==expected_total
                    results["stream" if stream else "nonstream"]=first
                cases[f"{hops}:{scenario}"]=results
        families[label]=cases
    count=sum(len(cases)*4 for cases in families.values())
    requests=sum(c["nonstream"]["requests"]*4 for cases in families.values() for c in cases.values())
    print(json.dumps({"sdk":genai.__version__,"transport":httpx2.__version__,"public_invocations":count,"mock_http_requests":requests,"families":families},indent=2,sort_keys=True))
if __name__=="__main__":asyncio.run(main())
