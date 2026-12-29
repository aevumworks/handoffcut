"""Real sync/async SDK retry against a fictional disk-spooled receiver."""
import asyncio,hashlib,json,sys
from contextlib import contextmanager
from email.message import Message
from pathlib import Path
from tempfile import TemporaryDirectory,TemporaryFile
import httpx2,openai
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from multipart_file_stage import stage,CHUNK

SIZE=8*1024**2
SOURCE=bytes(range(256))*256
CHANGED=b"Z"*CHUNK

def populate(path,chunk):
    h=hashlib.sha256()
    with path.open("wb") as f:
        for _ in range(SIZE//CHUNK):f.write(chunk);h.update(chunk)
    return h.hexdigest()

def hash_range(path,offset,length):
    h=hashlib.sha256()
    with path.open("rb") as f:
        f.seek(offset)
        while length:
            piece=f.read(min(CHUNK,length))
            if not piece:raise ValueError("source short")
            h.update(piece);length-=len(piece)
    return h.hexdigest()

def observe_spool(request,spool,length,pin):
    m=Message();m["Content-Type"]=request.headers["content-type"]
    boundary=b"--"+m.get_boundary().encode("ascii")
    spool.seek(0)
    expected=(boundary+b"\r\n",b'Content-Disposition: form-data; name="purpose"\r\n',
              b"\r\n",b"batch\r\n",boundary+b"\r\n",
              b'Content-Disposition: form-data; name="file"; filename="synthetic.bin"\r\n')
    if tuple(spool.readline(4096) for _ in expected)!=expected:raise ValueError("MIME headers")
    if spool.readline(4096).lower()!=b"content-type: application/octet-stream\r\n" or spool.readline(4096)!=b"\r\n":
        raise ValueError("MIME content type")
    h=hashlib.sha256();remaining=length
    while remaining:
        piece=spool.read(min(CHUNK,remaining))
        if not piece:raise ValueError("short payload")
        h.update(piece);remaining-=len(piece)
    if spool.read(2)!=b"\r\n" or spool.readline(4096)!=boundary+b"--\r\n" or spool.read(1):
        raise ValueError("closing boundary or payload length")
    return h.hexdigest()==pin

class State:
    def __init__(self,path,length,pin,mutation):
        self.path=path;self.length=length;self.pin=pin;self.mutation=mutation;self.matches=[]
    def response(self,matched):
        self.matches.append(matched)
        if len(self.matches)==1:
            if self.mutation=="between":populate(self.path,CHANGED)
            return httpx2.Response(503,headers={"retry-after-ms":"1"},
                json={"error":{"message":"fictional retry","type":"fixture"}})
        if len(self.matches)!=2:raise ValueError("unexpected third attempt")
        return httpx2.Response(200,json={"id":"file-fictional","object":"file","bytes":self.length,
            "created_at":1,"filename":"synthetic.bin","purpose":"batch","status":"processed"})

class SyncReceiver(httpx2.BaseTransport):
    def __init__(self,state):self.state=state
    def handle_request(self,req):
        with TemporaryFile() as spool:
            for chunk in req.stream:spool.write(chunk)
            return self.state.response(observe_spool(req,spool,self.state.length,self.state.pin))

class AsyncReceiver(httpx2.AsyncBaseTransport):
    def __init__(self,state):self.state=state
    async def handle_async_request(self,req):
        with TemporaryFile() as spool:
            async for chunk in req.stream:spool.write(chunk)
            return self.state.response(observe_spool(req,spool,self.state.length,self.state.pin))

@contextmanager
def prepare(path,source_pin,offset,length,mode):
    if mode=="staged":
        with stage(path,source_pin,offset,length,"synthetic.bin","application/octet-stream") as item:
            yield item
    else:
        if offset!=0 or length!=SIZE:raise ValueError("open control supports whole file only")
        with path.open("rb") as f:yield "synthetic.bin",f,"application/octet-stream"

def cases():
    for offset,length,mode in ((0,SIZE,"open"),(0,SIZE,"staged"),(CHUNK-3,4*1024**2+7,"staged")):
        for mutation in ("before","between"):yield offset,length,mode,mutation

def sync(root):
    rows=[]
    for offset,length,mode,mutation in cases():
        path=root/"source.bin";source_pin=populate(path,SOURCE)
        pin=hash_range(path,offset,length);state=State(path,length,pin,mutation)
        with prepare(path,source_pin,offset,length,mode) as item:
            if mutation=="before":populate(path,CHANGED)
            with httpx2.Client(transport=SyncReceiver(state)) as h,openai.OpenAI(api_key="fixture-only",
                base_url="https://example.invalid",http_client=h,max_retries=1) as client:
                result=client.files.create(file=item,purpose="batch")
            if result.bytes!=length:raise ValueError("fictional completion size")
        rows.append({"sdk":"sync","mode":mode,"mutation":mutation,"offset":offset,"bytes":length,
                     "matches":state.matches})
    return rows

async def asynchronous(root):
    rows=[]
    for offset,length,mode,mutation in cases():
        path=root/"source.bin";source_pin=populate(path,SOURCE)
        pin=hash_range(path,offset,length);state=State(path,length,pin,mutation)
        with prepare(path,source_pin,offset,length,mode) as item:
            if mutation=="before":populate(path,CHANGED)
            async with httpx2.AsyncClient(transport=AsyncReceiver(state)) as h,openai.AsyncOpenAI(api_key="fixture-only",
                base_url="https://example.invalid",http_client=h,max_retries=1) as client:
                result=await client.files.create(file=item,purpose="batch")
            if result.bytes!=length:raise ValueError("fictional completion size")
        rows.append({"sdk":"async","mode":mode,"mutation":mutation,"offset":offset,"bytes":length,
                     "matches":state.matches})
    return rows

def main():
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        rows=sync(root)+asyncio.run(asynchronous(root))
    if len(rows)!=12 or any(len(r["matches"])!=2 for r in rows):raise ValueError("incomplete native experiment")
    print(json.dumps({"openai":openai.__version__,"httpx2":httpx2.__version__,"cases":rows},indent=2))
if __name__=="__main__":main()
