"""Actual SDK multipart serialization into local consuming transports, no network."""
import argparse,asyncio,hashlib,json,tempfile,tracemalloc
from pathlib import Path
import httpx2
import openai
from streaming_upload_file import opened_upload

SIZE=32*1024*1024
NAME="demo.jsonl"
TYPE="application/octet-stream"
BLOCK=bytes(range(256))*256

class Receipt:
    """Narrow single-file test witness: known source length, bounded framing."""
    def __init__(self,request):
        self.boundary=request.headers["content-type"].split("boundary=",1)[1].encode("ascii")
        self.head=bytearray();self.tail=bytearray();self.started=False
        self.remaining=SIZE;self.digest=hashlib.sha256();self.content=0
    def feed(self,chunk):
        chunk=memoryview(chunk)
        if self.started:
            self.consume(chunk)
            return
        prefix=min(65536-len(self.head),len(chunk))
        self.head.extend(chunk[:prefix])
        pos=self.head.find(b'name="file"; filename="')
        end=self.head.find(b"\r\n\r\n",pos) if pos>=0 else -1
        if end<0:
            if len(self.head)>=65536:raise ValueError("multipart framing budget")
            return
        header=bytes(self.head[:end])
        assert b'filename="demo.jsonl"' in header
        assert b'name="purpose"' in header and b'batch' in header
        assert b'Content-Type: application/octet-stream' in header
        body=bytes(self.head[end+4:]);self.head.clear();self.started=True
        self.consume(memoryview(body))
        self.consume(chunk[prefix:])
    def consume(self,chunk):
        take=min(self.remaining,len(chunk))
        self.digest.update(chunk[:take]);self.remaining-=take;self.content+=len(chunk)
        if len(chunk)>take:
            if len(self.tail)+len(chunk)-take>65536:raise ValueError("multipart framing budget")
            self.tail.extend(chunk[take:])
    def finish(self):
        assert self.started and self.remaining==0
        assert bytes(self.tail)==b"\r\n--"+self.boundary+b"--\r\n",self.tail
        return self.digest.hexdigest()

class Sync(httpx2.BaseTransport):
    def __init__(self):self.hash=None
    def handle_request(self,request):
        witness=Receipt(request)
        for chunk in request.stream:witness.feed(chunk)
        self.hash=witness.finish()
        return httpx2.Response(200,json={"id":"file-local","object":"file"})
class Async(httpx2.AsyncBaseTransport):
    def __init__(self):self.hash=None
    async def handle_async_request(self,request):
        witness=Receipt(request)
        async for chunk in request.stream:witness.feed(chunk)
        self.hash=witness.finish()
        return httpx2.Response(200,json={"id":"file-local","object":"file"})

def observe(mode,kind,path,expected):
    transport=Sync() if kind=="sync" else Async()
    def sync_call(file):
        with openai.OpenAI(api_key="local-test",base_url="http://local.invalid/v1",http_client=httpx2.Client(transport=transport),max_retries=0) as client:
            return client.files.create(file=file,purpose="batch").id
    async def async_call(file):
        async with openai.AsyncOpenAI(api_key="local-test",base_url="http://local.invalid/v1",http_client=httpx2.AsyncClient(transport=transport),max_retries=0) as client:
            return (await client.files.create(file=file,purpose="batch")).id
    def call(file):return sync_call(file) if kind=="sync" else asyncio.run(async_call(file))
    tracemalloc.start()
    try:
        if mode=="stream":
            with opened_upload(path,NAME,TYPE) as file:
                handle=file[1];rid=call(file)
            assert handle.closed
        else:rid=call(path if mode=="path" else (NAME,path,TYPE))
        _,peak=tracemalloc.get_traced_memory()
    finally:tracemalloc.stop()
    assert rid=="file-local" and transport.hash==expected
    return {"sdk":openai.__version__,"kind":kind,"mode":mode,"bytes":SIZE,
            "payload_sha256":transport.hash,"peak_traced_bytes":peak}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["path","tuple","stream"]);p.add_argument("kind",choices=["sync","async"]);a=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/NAME;h=hashlib.sha256()
        with path.open("wb") as f:
            for _ in range(SIZE//len(BLOCK)):f.write(BLOCK);h.update(BLOCK)
        print(json.dumps(observe(a.mode,a.kind,path,h.hexdigest()),sort_keys=True))
