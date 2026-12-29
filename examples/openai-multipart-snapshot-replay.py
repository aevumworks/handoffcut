"""Actual SDK MockTransport calls with immutable pinned byte snapshots."""
import asyncio,hashlib,json,sys
from email.parser import BytesParser
from email.policy import default
from pathlib import Path
from tempfile import TemporaryDirectory
import httpx2,openai
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from multipart_file_snapshot import prepare
from multipart_file_contract import compile_contract
from multipart_field_receipt import review

RAW=b"prefix\nrecord-01\nrecord-02\n"
PIN=hashlib.sha256(RAW).hexdigest()

def observe(headers,body,expected,contract):
    msg=BytesParser(policy=default).parsebytes(("Content-Type: "+headers["content-type"]+"\r\nMIME-Version: 1.0\r\n\r\n").encode()+body)
    parts=list(msg.iter_parts())
    fp=[p for p in parts if p.get_param("name",header="content-disposition")=="file"]
    purpose=[p.get_payload(decode=True).decode("utf-8") for p in parts if p.get_param("name",header="content-disposition")=="purpose"]
    if len(fp)!=1:raise RuntimeError("invalid file count")
    payload=fp[0].get_payload(decode=True)
    verdict=review(contract,{"fields":{"purpose":purpose},"files":{"file":[hashlib.sha256(payload).hexdigest()]}})
    if payload!=expected or not verdict["matched"] or fp[0].get_filename()!="case.jsonl" or fp[0].get_content_type()!="application/jsonl":
        raise RuntimeError("snapshot contract mismatch")
    return {"bytes":len(payload),"matched":True}

def response():
    return httpx2.Response(200,json={"id":"file-fictional","object":"file","bytes":0,"created_at":1,"filename":"case.jsonl","purpose":"batch","status":"processed"})

def cases(root):
    for kind,a,b in (("whole",0,len(RAW)),("suffix",7,len(RAW)-7),("interior",7,9),("empty",len(RAW),0),("mutated-after-snapshot",7,9)):
        p=root/"case.bin";p.write_bytes(RAW)
        contract=compile_contract(p,PIN,a,b,"batch")
        prepared=prepare(p,PIN,a,b,"case.jsonl","application/jsonl")
        if kind=="mutated-after-snapshot":p.write_bytes(b"different fictional data")
        yield kind,prepared,RAW[a:a+b],contract

def sync(root):
    rows=[]
    for kind,prepared,expected,contract in cases(root):
        wire=[]
        def handle(req):
            wire.append(observe(req.headers,req.read(),expected,contract));return response()
        with httpx2.Client(transport=httpx2.MockTransport(handle)) as h,openai.OpenAI(api_key="test",base_url="https://example.invalid",http_client=h,max_retries=0) as client:
            client.files.create(file=prepared,purpose="batch")
        if len(wire)!=1:raise RuntimeError("unexpected request count")
        rows.append({"mode":"sync","case":kind,**wire[0]})
    return rows

async def asynchronous(root):
    rows=[]
    for kind,prepared,expected,contract in cases(root):
        wire=[]
        async def handle(req):
            wire.append(observe(req.headers,await req.aread(),expected,contract));return response()
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as h,openai.AsyncOpenAI(api_key="test",base_url="https://example.invalid",http_client=h,max_retries=0) as client:
            await client.files.create(file=prepared,purpose="batch")
        if len(wire)!=1:raise RuntimeError("unexpected request count")
        rows.append({"mode":"async","case":kind,**wire[0]})
    return rows

if __name__=="__main__":
    with TemporaryDirectory() as d:
        rows=sync(Path(d))+asyncio.run(asynchronous(Path(d)))
    if len(rows)!=10:raise RuntimeError("incomplete replay")
    print(json.dumps({"openai":openai.__version__,"httpx2":httpx2.__version__,"cases":rows},indent=2))
