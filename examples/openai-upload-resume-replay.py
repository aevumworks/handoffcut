"""Actual SDK mock transport: accepted, failed, cancelled, never admitted."""
import asyncio
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import httpx2
import openai
from upload_resume_plan import plan

async def trial():
    roster=["one","two","three","four"]
    events=[]; receiver_commits=[]; started=asyncio.Event(); blocked_response=asyncio.Event()
    async def handler(request):
        assert request.url.path=="/v1/files"
        # Invented multipart names are independent occurrence identifiers.
        raw=await request.aread()
        x=next(x for x in roster if ('filename="'+x+'.txt"').encode() in raw)
        if x=="one":
            receiver_commits.append("one")
            return httpx2.Response(200,json={"id":"file-fixture-1","object":"file","bytes":1,"created_at":1,"filename":"one.txt","purpose":"assistants","status":"processed"})
        if x=="two":
            await started.wait()
            return httpx2.Response(400,json={"error":{"message":"fixture"}})
        if x=="three":
            receiver_commits.append("three")
            started.set()
            await blocked_response.wait()
        raise AssertionError("unexpected late admission")
    async with openai.AsyncOpenAI(api_key="fixture",base_url="https://example.invalid/v1",max_retries=0,
          http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler))) as c:
        async def upload(x):
            events.append({"input":x,"event":"start"})
            try:
                r=await c.files.create(file=(x+".txt",b"x"),purpose="assistants")
            except asyncio.CancelledError:
                events.append({"input":x,"event":"cancelled"});raise
            except openai.BadRequestError:
                events.append({"input":x,"event":"error"});raise
            events.append({"input":x,"event":"accepted","file_id":r.id})
        await upload("one")
        tasks=[asyncio.create_task(upload(x)) for x in ["two","three"]]
        try:
            await asyncio.gather(*tasks)
        except openai.BadRequestError:
            for t in tasks:t.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
        else:
            raise AssertionError("failure expected")
    result=plan(roster,events,complete=True)
    assert result=={"reuse_candidates":{"one":"file-fixture-1"},"unadmitted_in_observed_operation":["four"],"reconcile":["two","three"]},result
    incomplete=plan(roster,events,complete=False)
    assert not incomplete["reuse_candidates"] and not incomplete["unadmitted_in_observed_operation"] and incomplete["reconcile"]==roster
    assert receiver_commits==["one","three"]
    print(json.dumps({"sdk":openai.__version__,"complete":result,"incomplete":incomplete,"fictional_receiver_commits":receiver_commits},sort_keys=True))
if __name__=="__main__":asyncio.run(trial())
