"""Mock SDK partial success and caller-visible acknowledgment mapping."""
import asyncio
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from upload_ack_mapping_receipt import review,sha
import json
import openai,httpx2
from openai import AsyncOpenAI,BadRequestError

async def owned_upload(client,files,limit,journal):
    """Unique filenames serve as explicit fixture IDs here only; see job-identity replay."""
    if len({file[0] for file in files})!=len(files):raise ValueError("fixture IDs must be unique")
    if type(limit) is not int or limit<1:raise ValueError("positive concurrency required")
    sem=asyncio.Semaphore(limit);failed=False;results=[None]*len(files)
    async def worker(i,file):
        nonlocal failed
        async with sem:
            if failed:return
            try:
                results[i]=await client.files.create(file=file,purpose="assistants")
                journal[file[0]]=results[i].id
            except BaseException:
                failed=True
                raise
    tasks=[asyncio.create_task(worker(i,file)) for i,file in enumerate(files)]
    try:await asyncio.gather(*tasks)
    except BaseException:
        failed=True
        for task in tasks:task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        raise
    return results

async def trial(mode,limit,scenario):
    total=limit+2;calls=[];events=[];active=0;max_active=0;batch_ids=[];journal={};response_before_caller={};started_names={};caller_returned=False
    initial=asyncio.Event();partial_ready=asyncio.Event();release=asyncio.Event();all_finished=asyncio.Event()
    file_ids=[(f"{i}.txt",b"x") for i in range(total)]
    def file(n):return {"id":f"file-{n}","object":"file","bytes":1,"created_at":1,"filename":f"{n}.txt","purpose":"assistants","status":"processed"}
    def batch():return {"id":"batch-fixture","object":"vector_store.files_batch","created_at":1,"vector_store_id":"vs_fixture","status":"completed","file_counts":{"total":total,"completed":total,"failed":0,"in_progress":0,"cancelled":0}}
    async def handler(req):
        nonlocal active,max_active
        if req.url.host!="fixture.invalid":raise ValueError("unexpected mock host")
        if req.url.path=="/v1/files" and req.method=="POST":
            import re
            body=await req.aread()
            matches=re.findall(br'filename="([0-9]+\.txt)"',body)
            if len(matches)!=1:raise ValueError("fixture input identity missing")
            name=matches[0].decode()
            n=len(calls)+1;started_names[n]=name;calls.append(n);events.append(["start",n]);active+=1;max_active=max(active,max_active)
            if len(calls)==limit:initial.set()
            if len(calls)==limit+1:partial_ready.set()
            try:
                if scenario=="failure" and n==1:
                    await initial.wait()
                    events.append(["failed",n])
                    return httpx2.Response(400,json={"error":{"message":"fictional bad file"}})
                if scenario=="partial_failure" and n==2:
                    await partial_ready.wait()
                    events.append(["failed",n]);return httpx2.Response(400,json={"error":{"message":"fictional second bad file"}})
                if scenario in ("failure","cancel") or (scenario=="partial_failure" and n>2):
                    await release.wait()
                events.append(["response",n])
                if not caller_returned:response_before_caller[name]=file(n)["id"]
                return httpx2.Response(200,json=file(n))
            except asyncio.CancelledError:
                events.append(["cancelled",n]);raise
            finally:
                active-=1
                if active==0 and len(calls)==total:all_finished.set()
        elif req.url.path=="/v1/vector_stores/vs_fixture/file_batches" and req.method=="POST":
            batch_ids.extend(json.loads(req.content)["file_ids"]);return httpx2.Response(200,json=batch())
        elif req.url.path=="/v1/vector_stores/vs_fixture/file_batches/batch-fixture" and req.method=="GET":
            return httpx2.Response(200,json=batch())
        raise ValueError("unexpected mock route")
    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler),trust_env=False) as http:
        async with AsyncOpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",http_client=http,max_retries=0) as client:
            async def work():
                if mode=="native":
                    return await client.vector_stores.file_batches.upload_and_poll(vector_store_id="vs_fixture",max_concurrency=limit,files=file_ids)
                results=await owned_upload(client,file_ids,limit,journal)
                return await client.vector_stores.file_batches.create_and_poll(vector_store_id="vs_fixture",file_ids=[f.id for f in results])
            task=asyncio.create_task(work())
            if scenario=="cancel":
                await asyncio.wait_for(initial.wait(),timeout=10);task.cancel()
            outcome=None
            try:
                await asyncio.wait_for(task,timeout=10);outcome="complete"
            except BadRequestError:outcome="bad_request"
            except asyncio.CancelledError:outcome="cancelled"
            caught=len(calls);pending=active;events.append(["caller",caught]);caller_returned=True
            caller_journal=dict(journal)
            release.set()
            if mode=="native" and scenario in ("failure","partial_failure"):
                await asyncio.wait_for(all_finished.wait(),timeout=10)
            await asyncio.sleep(0)
            final=len(calls);remaining=active
    return {"mode":mode,"limit":limit,"scenario":scenario,"outcome":outcome,
            "calls_at_caller":caught,"calls_final":final,"active_at_caller":pending,
            "active_final":remaining,"max_active":max_active,"batch_ids":sorted(batch_ids),"events":events,
            "response_before_caller":response_before_caller,"caller_journal":caller_journal,"journal_final":journal}

async def main():
    if (openai.__version__,httpx2.__version__)!=("3.76.1","2.18.2"):raise ValueError("pinned SDK")
    rows=[await trial(mode,k,scenario) for k in (1,2,4) for scenario in ("partial_failure","success") for mode in ("native","candidate")]

    def raw(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
    projected=[]
    for row in rows:
        approved=raw({"input_ids":[f"{i}.txt" for i in range(row["limit"]+2)]})
        evidence=raw({"trace_complete":True,"reference":row["response_before_caller"],
                      "caller_at_return":row["caller_journal"],"caller_final":row["journal_final"]})
        receipt=review(approved,evidence,sha(approved))
        expected=row["mode"]=="candidate"
        partial=row["scenario"]=="partial_failure"
        if (receipt["matched"]!=expected or receipt["reference_mappings"]!=(1 if partial else row["limit"]+2)
            or row["outcome"]!=("bad_request" if partial else "complete")
            or row["batch_ids"]!=([] if partial else sorted(row["response_before_caller"].values()))
            or (expected and (row["active_at_caller"] or row["calls_at_caller"]!=row["calls_final"]))):
            raise ValueError("native acknowledgment calibration differs")
        projected.append({"mode":row["mode"],"limit":row["limit"],"scenario":row["scenario"],
                          "outcome":row["outcome"],"receipt":receipt})
    print(json.dumps({"rows":projected,"network_requests":0,"sdk":"3.76.1","httpx2":"2.18.2"},indent=2,sort_keys=True))

if __name__=="__main__":asyncio.run(main())
