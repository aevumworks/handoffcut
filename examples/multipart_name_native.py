"""Actual SDK multipart metadata in a local in-memory transport; never network."""
import asyncio
from email.parser import BytesParser
from email.policy import default
from hashlib import sha256
import json
import httpx2
import openai
from multipart_name_receipt import compile_aliases,review

NAMES=["report.jsonl","批次.jsonl","résumé.jsonl","alpha beta.jsonl",
       'alpha"beta.jsonl',"alpha%22beta.jsonl","alpha\\beta.jsonl","a; b.jsonl"]
PAYLOADS={f"row-{i+1:02}":(json.dumps({"sample":i+1})+"\n").encode() for i in range(len(NAMES))}
SOURCE={key:{"source_name":name,"sha256":sha256(payload).hexdigest(),"media_type":"application/jsonl"}
        for (key,payload),name in zip(PAYLOADS.items(),NAMES)}
ALIAS=compile_aliases(SOURCE)
DIRECT={key:{**row,"wire_name":row["source_name"]} for key,row in SOURCE.items()}


def capture(request):
    if request.url.host!="example.invalid":raise RuntimeError("only in-memory synthetic receiver")
    msg=BytesParser(policy=default).parsebytes(("Content-Type: "+request.headers["content-type"]+"\r\nMIME-Version: 1.0\r\n\r\n").encode()+request.content)
    files=[p for p in msg.iter_parts() if p.get_param("name",header="content-disposition")=="file"]
    if len(files)!=1:raise RuntimeError("exactly one synthetic part expected")
    f=files[0]
    return {"wire_name":f.get_filename(),"media_type":f.get_content_type(),"sha256":sha256(f.get_payload(decode=True)).hexdigest()}


def sync(plan):
    out={}
    for key,row in plan.items():
        def handle(request):
            out[key]=capture(request)
            return httpx2.Response(200,json={"id":"file-test"})
        with openai.OpenAI(api_key="test",base_url="https://example.invalid/v1",
                http_client=httpx2.Client(transport=httpx2.MockTransport(handle))) as client:
            client.files.create(file=(row["wire_name"],PAYLOADS[key],"application/jsonl"),purpose="batch")
    return out


async def async_run(plan):
    out={}
    for key,row in plan.items():
        async def handle(request):
            await request.aread()
            out[key]=capture(request)
            return httpx2.Response(200,json={"id":"file-test"})
        async with openai.AsyncOpenAI(api_key="test",base_url="https://example.invalid/v1",
                http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handle))) as client:
            await client.files.create(file=(row["wire_name"],PAYLOADS[key],"application/jsonl"),purpose="batch")
    return out


if __name__=="__main__":
    rows={}
    for name,plan in (("direct",DIRECT),("alias",ALIAS)):
        for mode,got in (("sync",sync(plan)),("async",asyncio.run(async_run(plan)))):
            rows[name+"-"+mode]={"plan":plan,"observed":got,"receipt":review(plan,got)}
    print(json.dumps({"version":openai.__version__,"results":rows},ensure_ascii=True,sort_keys=True,indent=2))
