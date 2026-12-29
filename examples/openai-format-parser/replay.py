"""Real SDK offline response-format/parsed-result agreement replay."""
import asyncio
import copy
import json
import ssl
import sys
from pathlib import Path
import httpx2
import openai
from pydantic import BaseModel,ValidationError
from openai._base_client import get_platform
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from response_format_receipt import review

class Answer(BaseModel):
    answer: str
class Extended(BaseModel):
    answer: str
    number: int

def schema(model):
    return {"type":"json_schema","name":model.__name__,"strict":True,
            "schema":{"type":"object","properties":{"answer":{"type":"string"},**({"number":{"type":"integer"}} if model is Extended else {})},
                      "required":["answer"]+(["number"] if model is Extended else []),"additionalProperties":False}}

PLAIN={"type":"text"}
EXTENDED=schema(Extended)
cases=[
    ("base",Answer,None,False,"structured"),
    ("plain-overlay",Answer,PLAIN,False,"plain"),
    ("plain-no-parser",None,PLAIN,False,"plain"),
    ("plain-explicit-none",Answer,PLAIN,True,"plain"),
    ("extended-overlay",Answer,EXTENDED,False,"extended"),
    ("extended-explicit-parser",Answer,EXTENDED,True,"extended"),
    ("extended-matching-parser",Extended,EXTENDED,False,"extended"),
]
def fixture(kind):
    text={"plain":"plain answer","structured":'{"answer":"fixture"}',"extended":'{"answer":"fixture","number":7}'}[kind]
    message={"id":"msg_fixture","type":"message","role":"assistant","status":"completed","phase":"final_answer",
             "content":[{"type":"output_text","text":text,"annotations":[],"logprobs":[]}]}
    def response(status,output):
        return {"id":"resp_fixture","object":"response","created_at":0,"model":"fixture","status":status,
                "output":output,"parallel_tool_calls":True,"tool_choice":"auto","tools":[]}
    final=response("completed",[message])
    events=[{"type":"response.created","sequence_number":0,"response":response("in_progress",[])},
            {"type":"response.output_item.done","sequence_number":1,"output_index":0,"item":message},
            {"type":"response.completed","sequence_number":2,"response":final}]
    sse="".join("event: "+e["type"]+"\ndata: "+json.dumps(e)+"\n\n" for e in events).encode()
    return text,final,sse

get_platform()
TLS=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
def offline(event,args):
    if event in {"socket.connect","socket.getaddrinfo"}:raise AssertionError("network forbidden")
def args_for(item):
    name,model,override,explicit,kind=item
    args={"model":"fixture","input":"fictional"}
    if model is not None:args["text_format"]=model
    if override:args["extra_body"]={"text":{"format":copy.deepcopy(override)}}
    if explicit:args["parse_as"]=None if kind=="plain" else Extended
    return args

def recorder(kind,stream):
    sent=[];text,final,sse=fixture(kind)
    def capture(request):
        if request.method!="POST" or request.url.path!="/v1/responses":raise AssertionError("unexpected request")
        sent.append(json.loads(request.content))
        return httpx2.Response(200,headers={"content-type":"text/event-stream"},content=sse) if stream else httpx2.Response(200,json=final)
    return sent,text,capture

def verdict(item,mode,sent,expected,result,error):
    name,model,override,explicit,kind=item
    if len(sent)!=1:raise AssertionError((name,mode,"request count",len(sent)))
    wire=sent[0]["text"]["format"]
    expected_wire=override or {"type":"json_schema","strict":True,"name":"Answer",
        "schema":{"properties":{"answer":{"title":"Answer","type":"string"}},
                  "required":["answer"],"title":"Answer","type":"object","additionalProperties":False}}
    if wire!=expected_wire:raise AssertionError((name,mode,"wire mismatch"))
    parsed=result.output_parsed if result is not None else None
    parsed_fields=sorted(parsed.model_dump()) if parsed is not None else []
    output_exact=result is not None and result.output_text==expected
    intended_fields=[] if kind=="plain" else ["answer"] if kind=="structured" else ["answer","number"]
    result_receipt=review(expected_wire,wire,result.output_text if result is not None else None,
                          parsed.model_dump() if parsed is not None else None)
    matched=output_exact and parsed_fields==intended_fields and result_receipt["matched"]
    if matched!=(name not in {"plain-overlay","extended-overlay"}):raise AssertionError((name,mode,result_receipt))
    return {"case":name,"mode":mode,"wire_format":wire["type"],"error":error,
            "raw_text_exact":output_exact,"parsed_fields":parsed_fields,"matched":matched,"receipt":result_receipt}

def sync(item,stream):
    args=args_for(item);before=copy.deepcopy(args)
    kind=item[-1];sent,expected,capture=recorder(kind,stream)
    result=None;error=None
    with openai.OpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(capture),trust_env=False,verify=TLS)) as c:
        try:
            if stream:
                with c.responses.stream(**args) as s:result=s.get_final_response()
            else:result=c.responses.parse(**args)
        except ValidationError:error="ValidationError"
    if args!=before:raise AssertionError("caller args changed")
    return verdict(item,"sync-stream" if stream else "sync-parse",sent,expected,result,error)

async def asynchronous(item,stream):
    args=args_for(item);before=copy.deepcopy(args)
    kind=item[-1];sent,expected,capture=recorder(kind,stream)
    async def serve(request):return capture(request)
    result=None;error=None
    async with openai.AsyncOpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(serve),trust_env=False,verify=TLS)) as c:
        try:
            if stream:
                async with c.responses.stream(**args) as s:result=await s.get_final_response()
            else:result=await c.responses.parse(**args)
        except ValidationError:error="ValidationError"
    if args!=before:raise AssertionError("caller args changed")
    return verdict(item,"async-stream" if stream else "async-parse",sent,expected,result,error)

async def main():
    sys.addaudithook(offline)
    rows=[]
    for item in cases:
        for stream in (False,True):
            if stream and item[3]:continue # stream has no parse_as option
            rows.append(sync(item,stream))
            rows.append(await asynchronous(item,stream))
    print(json.dumps({"sdk":openai.__version__,"cases":rows},indent=2,sort_keys=True))
if __name__=="__main__":asyncio.run(main())
