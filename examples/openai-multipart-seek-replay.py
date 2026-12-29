"""Native OpenAI multipart source scope experiment; only fictional MockTransport."""
import asyncio,hashlib,io,json,sys
from email.parser import BytesParser
from email.policy import default
from pathlib import Path
from tempfile import TemporaryDirectory,NamedTemporaryFile
import httpx2,openai
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from multipart_field_receipt import review
from multipart_file_contract import compile_contract
from openai import OpenAI,AsyncOpenAI
DATA=b"prefix\nrecord-01\nrecord-02\n"; OFFSET=7
def parse(headers,raw,whole_contract,suffix_contract):
    m=BytesParser(policy=default).parsebytes(("Content-Type: "+headers["content-type"]+"\r\nMIME-Version: 1.0\r\n\r\n").encode()+raw)
    part=[p for p in m.iter_parts() if p.get_param("name",header="content-disposition")=="file"]
    if len(part)!=1:raise RuntimeError("unexpected multipart")
    payload=part[0].get_payload(decode=True)
    fields={}
    for x in m.iter_parts():
        name=x.get_param("name",header="content-disposition")
        if name!="file":fields.setdefault(name,[]).append(x.get_payload(decode=True).decode("utf8"))
    observed={"fields":fields,"files":{"file":[hashlib.sha256(payload).hexdigest()]}}
    return {"bytes":len(payload),"sha256":hashlib.sha256(payload).hexdigest(),"whole":payload==DATA,"suffix":payload==DATA[OFFSET:],"whole_receipt":review(whole_contract,observed),"suffix_receipt":review(suffix_contract,observed)}
def response():
    return httpx2.Response(200,json={"id":"file-fixture","object":"file","bytes":len(DATA),"created_at":1,"filename":"fixture.jsonl","purpose":"batch","status":"processed"})
class NonSeekable:
    def __init__(self,underlying):self.f=underlying
    def read(self,n=-1):return self.f.read(n)
    def tell(self):return self.f.tell()
    def seek(self,*a):raise io.UnsupportedOperation("fictional nonseekable")
    def seekable(self):return False
def fixture(kind,root,stack):
    p=root/"fixture.jsonl";p.write_bytes(DATA)
    if kind=="bytes":return DATA,None
    if kind=="path":return p,None
    if "named" in kind:
        f=stack.enter_context(NamedTemporaryFile(dir=root,suffix=".jsonl",mode="w+b"));f.write(DATA);f.flush()
    elif "memory" in kind:f=stack.enter_context(io.BytesIO(DATA))
    else:f=stack.enter_context(p.open("rb"))
    f.seek(OFFSET)
    if kind.startswith("nonseek"):f=NonSeekable(f)
    return (("fixture.jsonl",f,"application/jsonl") if "tuple" in kind else f),f
from contextlib import ExitStack
KS=["bytes","path","plain","plain_tuple","named","named_tuple","memory","memory_tuple","nonseek","nonseek_tuple"]
def run_sync(root,whole,suffix):
    rows=[]
    for k in KS:
        wire=[]
        def handler(req):
            wire.append(parse(req.headers,req.read(),whole,suffix));return response()
        with httpx2.Client(transport=httpx2.MockTransport(handler)) as h,OpenAI(api_key="test",http_client=h,max_retries=0) as c,ExitStack() as s:
            v,f=fixture(k,root,s);before=None if f is None else f.tell()
            try:c.files.create(file=v,purpose="batch");error=None
            except Exception as e:error=type(e).__name__
            after=None if f is None else f.tell()
        rows.append({"mode":"sync","kind":k,"offset_before":before,"offset_after":after,"error":error,"wire":wire})
    return rows
async def run_async(root,whole,suffix):
    rows=[]
    for k in KS:
        wire=[]
        async def handler(req):
            wire.append(parse(req.headers,await req.aread(),whole,suffix));return response()
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as h,AsyncOpenAI(api_key="test",http_client=h,max_retries=0) as c:
            with ExitStack() as s:
                v,f=fixture(k,root,s);before=None if f is None else f.tell()
                try:await c.files.create(file=v,purpose="batch");error=None
                except Exception as e:error=type(e).__name__
                after=None if f is None else f.tell()
        rows.append({"mode":"async","kind":k,"offset_before":before,"offset_after":after,"error":error,"wire":wire})
    return rows
def main():
    with TemporaryDirectory() as d:
        root=Path(d);approved=root/"approved.bin";approved.write_bytes(DATA)
        pin=hashlib.sha256(DATA).hexdigest()
        whole=compile_contract(approved,pin,0,len(DATA),"batch")
        suffix=compile_contract(approved,pin,OFFSET,len(DATA)-OFFSET,"batch")
        results=run_sync(root,whole,suffix)+asyncio.run(run_async(root,whole,suffix))
        if hashlib.sha256(approved.read_bytes()).hexdigest()!=pin:
            raise RuntimeError("approved source changed")
    observed=[w for c in results for w in c["wire"]]
    counts={"calls":len(results),"requests":len(observed),"whole_matches":sum(w["whole_receipt"]["matched"] for w in observed),"suffix_matches":sum(w["suffix_receipt"]["matched"] for w in observed),"no_dispatch":sum(not c["wire"] for c in results)}
    if counts!={"calls":20,"requests":16,"whole_matches":14,"suffix_matches":2,"no_dispatch":4}:
        raise RuntimeError("native source scope changed")
    if any(w["whole"]!=w["whole_receipt"]["matched"] or w["suffix"]!=w["suffix_receipt"]["matched"] for w in observed):
        raise RuntimeError("receiver receipt differs from independent byte oracle")
    print(json.dumps({"openai":openai.__version__,"httpx2":httpx2.__version__,"counts":counts,"results":results},indent=2))
if __name__=="__main__":main()
