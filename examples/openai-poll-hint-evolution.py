import asyncio,json
from unittest.mock import patch
import httpx2
from openai import OpenAI,AsyncOpenAI,omit,__version__
if __version__!="3.76.1":raise RuntimeError("expected SDK version")
SCENARIOS=[("increasing",[10,40,90],None),("decreasing",[90,40,10],None),("constant",[40,40,40],None),("explicit",[10,40,90],25)]
async def case(async_mode,kind,name,hints,explicit):
    delays=[];requests=[]
    def http(req):
        n=len(requests)
        if req.method!="GET" or n>=4:raise RuntimeError("unexpected request")
        requests.append(req.headers.get("X-Stainless-Custom-Poll-Interval"))
        pending=n<3
        body={"id":"fixture","created_at":1,"vector_store_id":"vs_fixture","status":"in_progress" if pending else "completed"}
        if kind=="file":body.update(object="vector_store.file",usage_bytes=10,last_error=None)
        else:body.update(object="vector_store.files_batch",file_counts={"in_progress":int(pending),"completed":int(not pending),"failed":0,"cancelled":0,"total":1})
        return httpx2.Response(200,json=body,headers={"openai-poll-after-ms":str(hints[n%3])})
    interval=explicit if explicit is not None else omit
    if async_mode:
        async def sleep(x):delays.append(x)
        async with AsyncOpenAI(api_key="fixture",base_url="https://example.invalid/v1",max_retries=0,http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(http),trust_env=False)) as c:
            res=c.vector_stores.files if kind=="file" else c.vector_stores.file_batches
            with patch.object(res,"_sleep",new=sleep):
                r=await res.poll("fixture",vector_store_id="vs_fixture",poll_interval_ms=interval)
    else:
        with OpenAI(api_key="fixture",base_url="https://example.invalid/v1",max_retries=0,http_client=httpx2.Client(transport=httpx2.MockTransport(http),trust_env=False)) as c:
            res=c.vector_stores.files if kind=="file" else c.vector_stores.file_batches
            with patch.object(res,"_sleep",new=delays.append):
                r=res.poll("fixture",vector_store_id="vs_fixture",poll_interval_ms=interval)
    if r.status!="completed" or len(requests)!=4 or len(delays)!=3:raise RuntimeError("unexpected response")
    return {"async":async_mode,"kind":kind,"name":name,"hints":hints,"explicit":explicit,"requests":requests,"waits_ms":[round(x*1000) for x in delays]}
async def main():
    out=[]
    for a in (False,True):
        for k in ("file","batch"):
            for name,hints,explicit in SCENARIOS:out.append(await case(a,k,name,hints,explicit))
    print(json.dumps(out,indent=2))
asyncio.run(main())
