"""Actual SDK retry serialization in a fake transport; no server-side effect claims."""
import asyncio
import hashlib
import json
from pathlib import Path
import tempfile
import httpx2
import openai
import streaming_upload_native as native
from streaming_upload_file import opened_upload

SIZE=256*1024
native.SIZE=SIZE
PAYLOAD=bytes(range(256))*(SIZE//256)


class Attempts:
    def __init__(self,kind):
        self.kind=kind;self.rows=[]
    def partial(self,witness):
        if self.kind=="write" and not self.rows and 0<witness.remaining<SIZE:
            self.rows.append(dict(length=SIZE-witness.remaining,complete=False,sha256=witness.digest.hexdigest()))
            raise httpx2.WriteError("invented local partial write")
    def finish(self,witness):
        self.rows.append(dict(length=SIZE,complete=True,sha256=witness.finish()))
        if self.kind=="rate" and len(self.rows)==1:
            return httpx2.Response(429,headers={"retry-after-ms":"1"},json={"error":{"message":"local rate limit"}})
        return httpx2.Response(200,json={"id":"file-local","object":"file"})


class Sync(httpx2.BaseTransport):
    def __init__(self,attempts):self.attempts=attempts
    def handle_request(self,request):
        w=native.Receipt(request)
        for chunk in request.stream:
            w.feed(chunk);self.attempts.partial(w)
        return self.attempts.finish(w)


class Async(httpx2.AsyncBaseTransport):
    def __init__(self,attempts):self.attempts=attempts
    async def handle_async_request(self,request):
        w=native.Receipt(request)
        async for chunk in request.stream:
            w.feed(chunk);self.attempts.partial(w)
        return self.attempts.finish(w)


def run():
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/native.NAME;p.write_bytes(PAYLOAD)
        for mode in ("sync","async"):
            for kind in ("write","rate"):
                attempts=Attempts(kind)
                async def call_async(file):
                    async with openai.AsyncOpenAI(api_key="local-test",base_url="http://local.invalid/v1",
                        http_client=httpx2.AsyncClient(transport=Async(attempts)),max_retries=1) as client:
                        return (await client.files.create(file=file,purpose="batch")).id
                with opened_upload(p,native.NAME,native.TYPE) as file:
                    handle=file[1]
                    if mode=="sync":
                        with openai.OpenAI(api_key="local-test",base_url="http://local.invalid/v1",
                            http_client=httpx2.Client(transport=Sync(attempts)),max_retries=1) as client:
                            result=client.files.create(file=file,purpose="batch").id
                    else:result=asyncio.run(call_async(file))
                assert result=="file-local" and handle.closed and p.read_bytes()==PAYLOAD
                assert len(attempts.rows)==2
                for row in attempts.rows:
                    assert row["sha256"]==hashlib.sha256(PAYLOAD[:row["length"]]).hexdigest()
                assert attempts.rows[1]["complete"]
                rows.append(dict(mode=mode,fault=kind,attempts=attempts.rows,owned_handle_closed=handle.closed))
    return dict(sdk=openai.__version__,httpx2=httpx2.__version__,source_bytes=SIZE,cases=rows,network_called=False)

if __name__=="__main__":print(json.dumps(run(),indent=2))
