"""Actual OpenAI vector helper under asyncio/trio; fictional receiver ledger."""
import json
import sys
from pathlib import Path
from importlib.metadata import version
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from upload_effect_cut import review
import anyio
import httpx2
from openai import AsyncOpenAI,BadRequestError

async def experiment(concurrency,backend):
    release=anyio.Event(); second_committed=anyio.Event(); finished=anyio.Event()
    started=[]; committed=[]; acknowledged=[]; cancelled=[]; batches=[]
    end_count=0
    def result(i):
        return httpx2.Response(200,json={"id":f"file-{i}","object":"file","bytes":1,"created_at":1,"filename":f"{i}.txt","purpose":"assistants","status":"processed"})
    async def handler(request):
        nonlocal end_count
        if request.url.path != "/v1/files":
            batches.append(request.url.path)
            raise RuntimeError("unexpected batch creation")
        i=len(started)+1
        started.append(i)
        try:
            if i==1:
                if concurrency>1:await second_committed.wait()
                return httpx2.Response(400,json={"error":{"message":"fictional rejection"}})
            if i==2 and concurrency>1:
                # The receiver records a side effect before the response is returned.
                committed.append(i);second_committed.set()
                await release.wait()
            else:
                await release.wait();committed.append(i)
            acknowledged.append(i)
            return result(i)
        except anyio.get_cancelled_exc_class():
            cancelled.append(i)
            raise
        finally:
            end_count+=1
            if end_count==4:finished.set()
    def snapshot():return {"started":sorted(started),"receiver_committed":sorted(committed),"response_created":sorted(acknowledged),"cancelled":sorted(cancelled),"batch_requests":len(batches)}
    http=httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    async with AsyncOpenAI(api_key="fictional",http_client=http,max_retries=0,base_url="https://example.invalid/v1") as client:
        try:
            with anyio.fail_after(3):
                await client.vector_stores.file_batches.upload_and_poll(vector_store_id="vs_fictional",max_concurrency=concurrency,files=[(f"{i}.txt",b"x") for i in range(1,5)])
        except BadRequestError:error="BadRequestError"
        except BaseExceptionGroup as e:
            if not all(isinstance(x,BadRequestError) for x in e.exceptions):raise
            error="ExceptionGroup[BadRequestError]"
        else:raise RuntimeError("expected refusal")
        caught=snapshot()
        release.set()
        if backend=="asyncio":
            with anyio.fail_after(3):await finished.wait()
        # Trio's nursery exit is the cleanup boundary; no wait for unstarted uploads.
        await anyio.sleep(0)
        final=snapshot()
    return {"backend":backend,"concurrency":concurrency,"error":error,"caught":caught,"final":final}

if __name__=="__main__":
    versions={n:version(n) for n in ("openai","httpx2","anyio","trio")}
    if versions!={"openai":"3.76.1","httpx2":"2.18.2","anyio":"4.16.0","trio":"0.33.0"}:raise RuntimeError("wrong versions")
    rows=[]
    for backend in ("asyncio","trio"):
        for concurrency in (1,2):
            for repeat in range(8):
                row=anyio.run(experiment,concurrency,backend,backend=backend)
                verdict=review(row["caught"],row["final"])
                if row["final"]["batch_requests"] or verdict["retry_authorized"]:raise RuntimeError(row)
                if backend=="asyncio":
                    if not verdict["started_after_return"] or len(row["final"]["receiver_committed"])!=3 or len(verdict["receiver_committed_after_return"])!=4-concurrency:raise RuntimeError(row)
                else:
                    if verdict["started_after_return"] or verdict["receiver_committed_after_return"] or len(verdict["receiver_committed_and_cancelled"])!=concurrency-1 or len(verdict["receiver_committed_without_response"])!=concurrency-1:raise RuntimeError(row)
                rows.append({**row,"receipt":verdict})
    print(json.dumps({"versions":versions,"native_calls":len(rows),"sample_rows":rows[::8],"invariant_passes":len(rows)},indent=2))
