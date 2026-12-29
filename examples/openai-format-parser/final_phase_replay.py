"""Actual SDK parse/stream, explicit final phase vs convenience projections."""
import asyncio
import copy
import json
import ssl
import sys
from pathlib import Path
import openai,httpx2
from openai._base_client import get_platform
from pydantic import BaseModel
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from final_phase_receipt import select_final

class Answer(BaseModel):
    answer: str

def message(id,phase,answer,status="completed"):
    return {"id":id,"type":"message","role":"assistant","status":status,"phase":phase,
            "content":[{"type":"output_text","text":json.dumps({"answer":answer},separators=(",",":")),
                        "annotations":[],"logprobs":[]}]}

def fixture(label):
    first=message("comment","commentary","draft")
    last=message("final","final_answer","approved")
    items={
        "single":[last],
        "comment-first":[first,last],
        "comment-last":[last,first],
        "two-finals":[last,message("other","final_answer","alternate")],
        "no-final":[first],
        "unmarked":[message("unknown",None,"approved")],
        "duplicate-owner":[first,dict(last,id="comment")],
        "incomplete-final":[dict(last,status="incomplete")],
        "two-parts":[dict(last,content=last["content"]+message("x","final_answer","alternate")["content"])],
        "two-commentary":[first,message("other","commentary","second draft"),last],
    }[label]
    def response(status,output):
        return {"id":"resp_fixture","object":"response","created_at":0,"model":"fixture","status":status,
                "output":output,"parallel_tool_calls":True,"tool_choice":"auto","tools":[]}
    final=response("completed",items)
    events=[{"type":"response.created","sequence_number":0,"response":response("in_progress",[])}]
    events.extend({"type":"response.output_item.done","sequence_number":i+1,"output_index":i,"item":item}
                  for i,item in enumerate(items))
    events.append({"type":"response.completed","sequence_number":len(items)+1,"response":final})
    sse="".join("event: "+e["type"]+"\ndata: "+json.dumps(e)+"\n\n" for e in events).encode()
    return final,sse

get_platform()
TLS=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
def offline(event,args):
    if event in {"socket.connect","socket.getaddrinfo"}:raise AssertionError("network forbidden")

def capture(label,stream):
    final,sse=fixture(label);sent=[]
    def handle(req):
        assert req.method=="POST" and req.url.path=="/v1/responses"
        sent.append(json.loads(req.content))
        return httpx2.Response(200,headers={"content-type":"text/event-stream"},content=sse) if stream else httpx2.Response(200,json=final)
    return sent,handle

def project(label,resp,sent):
    assert len(sent)==1
    wire=sent[0]["text"]["format"]
    expected={"type":"json_schema","strict":True,"name":"Answer",
        "schema":{"properties":{"answer":{"title":"Answer","type":"string"}},
                  "required":["answer"],"title":"Answer","type":"object","additionalProperties":False}}
    assert wire==expected
    picked=resp.output_parsed
    naive=picked.answer if picked is not None else None
    try:
        selected=select_final(resp,expected,wire)
        result=selected["parsed"]["answer"]
        owner=selected["message_id"]
    except ValueError:result=owner=None
    good=label in {"single","comment-first","comment-last","two-commentary"}
    assert (result=="approved" and owner=="final")==good,(label,result,owner)
    return {"sdk_first_parsed":naive,"aggregate_output_text":resp.output_text,
            "explicit_final":result,"owner":owner,"accepted":good}

def sync(label,stream,projection=project):
    sent,handle=capture(label,stream)
    args=dict(model="fixture",input="fictional",text_format=Answer)
    with openai.OpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,
                       http_client=httpx2.Client(transport=httpx2.MockTransport(handle),trust_env=False,verify=TLS)) as c:
        try:
            if stream:
                with c.responses.stream(**args) as s:r=s.get_final_response()
            else:r=c.responses.parse(**args)
        except RuntimeError as exc:
            if label!="duplicate-owner" or not stream or "conflicting output identities" not in str(exc):raise
            assert len(sent)==1
            return {"sdk_error":"conflicting output identities","accepted":False}
    return projection(label,r,sent)

async def asynchronous(label,stream,projection=project):
    sent,handle=capture(label,stream)
    async def serve(req):return handle(req)
    args=dict(model="fixture",input="fictional",text_format=Answer)
    async with openai.AsyncOpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,
                       http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(serve),trust_env=False,verify=TLS)) as c:
        try:
            if stream:
                async with c.responses.stream(**args) as s:r=await s.get_final_response()
            else:r=await c.responses.parse(**args)
        except RuntimeError as exc:
            if label!="duplicate-owner" or not stream or "conflicting output identities" not in str(exc):raise
            assert len(sent)==1
            return {"sdk_error":"conflicting output identities","accepted":False}
    return projection(label,r,sent)

async def main():
    sys.addaudithook(offline)
    out={}
    for label in ("single","comment-first","comment-last","two-finals","no-final","unmarked","duplicate-owner","incomplete-final","two-parts","two-commentary"):
        rows=[sync(label,False),sync(label,True),await asynchronous(label,False),await asynchronous(label,True)]
        assert rows[0]==rows[2] and rows[1]==rows[3],(label,rows)
        if label!="duplicate-owner":assert rows[0]==rows[1],(label,rows)
        out[label]={"parse":rows[0],"stream":rows[1]}
    print(json.dumps({"sdk":openai.__version__,"invocations":40,"cases":out},sort_keys=True,indent=2))

if __name__=="__main__":asyncio.run(main())
