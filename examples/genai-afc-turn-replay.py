"""Actual Gemini sync/async automatic function continuation (fictional transport)."""
import asyncio
import hashlib
import json
from pathlib import Path
import sys

import httpx2
from google import genai
from google.genai import types

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from turn_prefix_receipt import encode, review


def text(role,*parts):
    return {"role":role,"parts":[{"text":p} for p in parts]}


def fixtures():
    return {
        "text_boundary":(["first",text("model","mid"),"second"],
                         [text("user","first"),text("model","mid"),text("user","second")]),
        "same_role_boundary":(["first",text("user","mid"),"second"],
                              [text("user","first"),text("user","mid"),text("user","second")]),
        "two_boundaries":(["a","b",text("model","c"),"d",text("model","e"),"f"],
                          [text("user","a","b"),text("model","c"),text("user","d"),text("model","e"),text("user","f")]),
        "leading_boundary":([text("model","begin"),"a","b"],
                            [text("model","begin"),text("user","a","b")]),
        "trailing_boundary":(["a","b",text("model","end")],
                             [text("user","a","b"),text("model","end")]),
        "parts_only":(["a",{"text":"b"},"c"],[text("user","a","b","c")]),
    }


async def invoke(case,mode,typed,stream=False):
    source,expected=fixtures()[case]
    source=[types.Content.model_validate(x) if typed and isinstance(x,dict) and set(x)=={"role","parts"} else x for x in source]
    wire=[]; tool_count=0
    def lookup(value:str)->dict:
        """Look up a fictional value.

        Args:
          value: Fixture value.
        """
        nonlocal tool_count
        tool_count+=1
        return {"echo":value}
    call={"role":"model","parts":[{"functionCall":{"name":"lookup","args":{"value":"x"}}}]}
    answer={"role":"user","parts":[{"functionResponse":{"name":"lookup","response":{"result":{"echo":"x"}}}}]}
    def recv(req):
        assert req.url.host=="127.0.0.1" and req.url.port==1 and req.method=="POST"
        wire.append(json.loads(req.content)["contents"])
        assert len(wire)<=2
        content=call if len(wire)==1 else text("model","finished")
        body={"candidates":[{"content":content,"finishReason":"STOP"}]}
        if stream:
            return httpx2.Response(200,headers={"Content-Type":"text/event-stream"},
                                   text="data: "+json.dumps(body)+"\n\n")
        return httpx2.Response(200,json=body)
    async def arecv(req):return recv(req)
    with httpx2.Client(transport=httpx2.MockTransport(recv)) as s:
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(arecv)) as a:
            client=genai.Client(api_key="fictional",http_options={"base_url":"http://127.0.0.1:1","httpx_client":s,"httpx_async_client":a})
            try:
                args={"model":"fixture","contents":source,"config":{"tools":[lookup],"automatic_function_calling":{"maximum_remote_calls":2}}}
                if stream:
                    if mode=="async":
                        responses=[r async for r in await client.aio.models.generate_content_stream(**args)]
                    else:
                        responses=list(client.models.generate_content_stream(**args))
                    assert responses[-1].text=="finished"
                else:
                    response=await client.aio.models.generate_content(**args) if mode=="async" else client.models.generate_content(**args)
                    assert response.text=="finished"
            finally:await client.aio.aclose();client.close()
    assert len(wire)==2 and tool_count==1
    approved=encode({"schema":"handoffcut.turn-prefix.v1","initial":expected,"continuation":[call,answer]})
    verdict=review(approved,encode({"requests":wire}),hashlib.sha256(approved).hexdigest())
    return verdict


async def replay():
    assert genai.__version__=="3.12.0" and httpx2.__version__=="2.18.2"
    rows={}
    for case in fixtures():
        rows[case]={}
        for typed in (False,True):
            s=await invoke(case,"sync",typed);a=await invoke(case,"async",typed)
            assert s==a,(case,typed,s,a)
            rows[case]["typed" if typed else "dict"]=s
        assert rows[case]["dict"]["first"]["matched"]
        assert rows[case]["typed"]["matched"]
    failing=[k for k,r in rows.items() if not r["dict"]["matched"]]
    assert set(failing)=={"text_boundary","same_role_boundary","two_boundaries","trailing_boundary"}
    return {"sdk":genai.__version__,"transport":httpx2.__version__,"public_invocations":24,"mock_http_requests":48,"dict_continuation_mismatch_cases":failing,"cases":rows}


if __name__=="__main__":
    print(json.dumps(asyncio.run(replay()),sort_keys=True,indent=2))
