"""Verify the helper owns the handle on local SDK failure and cancellation."""
import asyncio,tempfile
from pathlib import Path
import httpx2,openai
from streaming_upload_file import opened_upload

class Fail(httpx2.BaseTransport):
    calls=0
    def handle_request(self,request):
        self.calls+=1
        next(iter(request.stream))
        raise httpx2.ConnectError("invented local failure")
class Cancel(httpx2.AsyncBaseTransport):
    calls=0
    async def handle_async_request(self,request):
        self.calls+=1
        async for _ in request.stream:break
        raise asyncio.CancelledError()

def main():
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"demo.jsonl";path.write_bytes(b"local")
        t=Fail()
        try:
            with opened_upload(path,"demo.jsonl") as file:
                handle=file[1]
                with openai.OpenAI(api_key="local-test",base_url="http://local.invalid/v1",http_client=httpx2.Client(transport=t),max_retries=0) as sdk:
                    sdk.files.create(file=file,purpose="batch")
        except openai.APIConnectionError:pass
        else:raise AssertionError("expected local connection failure")
        assert handle.closed and t.calls==1
        async def canceled():
            t=Cancel()
            try:
                with opened_upload(path,"demo.jsonl") as file:
                    handle=file[1]
                    async with openai.AsyncOpenAI(api_key="local-test",base_url="http://local.invalid/v1",http_client=httpx2.AsyncClient(transport=t),max_retries=0) as sdk:
                        await sdk.files.create(file=file,purpose="batch")
            except asyncio.CancelledError:pass
            else:raise AssertionError("expected cancellation")
            assert handle.closed and t.calls==1
        asyncio.run(canceled())
        assert path.read_bytes()==b"local"
    print("local error and cancellation: handle closed, source unchanged")
if __name__=="__main__":main()
