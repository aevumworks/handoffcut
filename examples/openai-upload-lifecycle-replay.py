"""Native SDK mocked HTTP: queued upload admission after helper failure."""
import asyncio
import json
import httpx2
import openai
from openai import omit

async def candidate(resource, vector_store_id, *, files, max_concurrency):
    """Experimental asyncio-only adapter, not an SDK patch or remote rollback."""
    uploaded = []
    failed = False
    semaphore = asyncio.Semaphore(max_concurrency)

    async def upload(file):
        nonlocal failed
        async with semaphore:
            if failed:
                return
            try:
                uploaded.append(await resource._client.files.create(file=file, purpose="assistants"))
            except BaseException:
                failed = True
                raise

    tasks = [asyncio.create_task(upload(file)) for file in files]
    try:
        await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise
    return await resource.create_and_poll(vector_store_id=vector_store_id,
        file_ids=[f.id for f in uploaded], poll_interval_ms=omit, chunking_strategy=omit)

async def trial(mode, outcome, concurrency):
    n = concurrency + 3
    trace = []
    all_active = asyncio.Event()
    release = asyncio.Event()
    finished = asyncio.Event()
    batch_ids = []
    count = 0

    async def handler(request):
        nonlocal count
        if request.url.path.endswith("/file_batches") and request.method == "POST":
            trace.append(("batch", 0))
            batch_ids.extend(json.loads(await request.aread())["file_ids"])
        elif request.url.path == "/v1/files":
            count += 1
            i = count
            trace.append(("start", i))
            if count == concurrency:
                all_active.set()
            if outcome == "failure" and i == 1:
                await all_active.wait()
                trace.append(("failed", i))
                return httpx2.Response(400, json={"error": {"message": "fixture failure"}})
            if outcome != "success":
                try:
                    await release.wait()
                except asyncio.CancelledError:
                    trace.append(("cancel", i))
                    raise
            trace.append(("finish", i))
            if i == n:
                finished.set()
            return httpx2.Response(200, json={"id": f"file-{i}", "object": "file",
                 "bytes": 1, "created_at": 1, "filename": f"{i}.txt",
                 "purpose": "assistants", "status": "processed"})
        elif not (request.method == "GET" and "/file_batches/" in request.url.path):
            raise AssertionError(f"unexpected mocked request {request.method} {request.url.path}")
        return httpx2.Response(200, json={"id": "batch-fixture", "object": "vector_store.files_batch",
            "created_at": 1, "vector_store_id": "vs-fixture", "status": "completed",
            "file_counts": {"in_progress": 0, "completed": n, "failed": 0, "cancelled": 0, "total": n}})

    async with openai.AsyncOpenAI(api_key="fixture", base_url="https://example.invalid/v1",
        max_retries=0, http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler))) as client:
        resource = client.vector_stores.file_batches
        args = dict(files=[(f"{i}.txt", b"x") for i in range(n)], max_concurrency=concurrency)
        task = asyncio.create_task(candidate(resource, "vs-fixture", **args) if mode == "candidate"
                                   else resource.upload_and_poll("vs-fixture", **args))
        try:
            if outcome == "cancel":
                await asyncio.wait_for(all_active.wait(), 5)
                task.cancel()
            await asyncio.wait_for(task, 5)
            returned = "success"
        except openai.BadRequestError:
            returned = "failure"
        except asyncio.CancelledError:
            returned = "cancel"
        trace.append(("returned", 0))
        release.set()
        if outcome == "failure" and mode == "baseline":
            await asyncio.wait_for(finished.wait(), 5)
        await asyncio.sleep(0)
    assert returned == outcome
    before = trace.index(("returned", 0))
    starts = {i for event, i in trace if event == "start"}
    settled = {i for event, i in trace[:before] if event in ("finish","cancel","failed")}
    post_return = any(event == "start" for event, _ in trace[before+1:])
    return {"mode": f"{mode}-{outcome}-{concurrency}", "planned": n, "initial_concurrency": concurrency,
            "outcome": returned, "admitted": len(starts), "post_return_admission": post_return,
            "all_admitted_settled_before_return": starts == settled,
            "batch_count": sum(event == "batch" for event, _ in trace),
            "batch_exact_ids": sorted(batch_ids) == sorted(f"file-{i}" for i in range(1,n+1))}

async def main():
    rows = [await trial(mode,outcome,c) for mode in ("baseline","candidate")
            for outcome in ("failure","success","cancel") for c in (1,2,3)]
    print(json.dumps({"sdk": openai.__version__, "httpx2": httpx2.__version__, "results": rows},
                     sort_keys=True, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
