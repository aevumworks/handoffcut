"""Actual offline SDK invocation using the restricted fresh-format builder."""
import asyncio
import json
import sys
import httpx2
import openai
from replay import Answer,Extended,PLAIN,EXTENDED,recorder,offline,TLS
from fresh_format_args import build
from response_format_receipt import review

def expected_format(model):
    if model is None:return PLAIN
    props={"answer":{"title":"Answer","type":"string"}}
    if model is Extended:props["number"]={"title":"Number","type":"integer"}
    return {"type":"json_schema","strict":True,"name":model.__name__,
            "schema":{"properties":props,"required":list(props),"title":model.__name__,
                      "type":"object","additionalProperties":False}}

cases=[("plain",None,"plain",None),("base",Answer,"structured",None),
       ("extended",Extended,"extended",None),
       ("stale-plain",Answer,"plain",{"text":{"format":PLAIN}}),
       ("stale-extended",Answer,"extended",{"text":{"format":EXTENDED}}),
       ("stale-history",Answer,"plain",{"input":[]})]

def make(case):
    _,model,_,override=case
    return build(model="fixture",input_text="fictional",output_model=model,extra_body=override or {"metadata":{"label":"approved"}})

def accepted(case,mode,sent,result,expected):
    label,model,kind,override=case
    if len(sent)!=1:raise AssertionError("unexpected request count")
    if sent[0].get("metadata")!={"label":"approved"}:raise AssertionError("allowed metadata changed")
    parsed=result.output_parsed
    row=review(expected_format(model),sent[0]["text"]["format"],result.output_text,parsed.model_dump() if parsed else None)
    if not row["matched"] or result.output_text!=expected:raise AssertionError((label,mode,row))
    return {"case":label,"mode":mode,"dispatched":len(sent),**row}

def rejected(case,mode,sent):
    if sent:raise AssertionError("rejected call was dispatched")
    return {"case":case[0],"mode":mode,"dispatched":0,"rejected_before_dispatch":True}

def sync(case,stream):
    sent,expected,capture=recorder(case[2],stream)
    mode="sync-stream" if stream else "sync-parse"
    with openai.OpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(capture),trust_env=False,verify=TLS)) as c:
        try:args=make(case)
        except ValueError:return rejected(case,mode,sent)
        if stream:
            with c.responses.stream(**args) as s:result=s.get_final_response()
        else:result=c.responses.parse(**args)
    return accepted(case,mode,sent,result,expected)

async def asynchronous(case,stream):
    sent,expected,capture=recorder(case[2],stream)
    mode="async-stream" if stream else "async-parse"
    async def serve(request):return capture(request)
    async with openai.AsyncOpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(serve),trust_env=False,verify=TLS)) as c:
        try:args=make(case)
        except ValueError:return rejected(case,mode,sent)
        if stream:
            async with c.responses.stream(**args) as s:result=await s.get_final_response()
        else:result=await c.responses.parse(**args)
    return accepted(case,mode,sent,result,expected)

async def main():
    sys.addaudithook(offline)
    rows=[]
    for case in cases:
        for stream in (False,True):
            rows.append(sync(case,stream));rows.append(await asynchronous(case,stream))
    if sum(row["dispatched"] for row in rows)!=12:raise AssertionError("expected 12 dispatched controls")
    print(json.dumps({"cases":rows},indent=2,sort_keys=True))
if __name__=="__main__":asyncio.run(main())
