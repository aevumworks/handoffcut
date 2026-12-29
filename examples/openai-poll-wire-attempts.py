import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch
import openai,httpx2
from openai import _base_client as base,_retry as retry
from openai.lib import rate_limit_retry_budget
from polling_deadline import poll_until
MS=10**6
CASES=[("429_retry",429,800,1,False),("503_retry",503,800,1,False),
       ("429_scoped",429,800,1,True),("503_scoped",503,800,1,True),
       ("429_no_retry",429,800,0,False),("503_no_retry",503,800,0,False),
       ("429_short_scoped",429,100,1,True),("success",200,0,1,False)]
def case(label,code,hint,retries,scope):
    t=0;logical=[];physical=[];sleeps=[]
    def clock():return t
    def sleep(seconds):
        nonlocal t
        delay=round(seconds*1000);sleeps.append(delay);t+=delay*MS
    timer=SimpleNamespace(monotonic=lambda:t/1e9,time=lambda:1700000000+t/1e9,sleep=sleep)
    def handle(req):
        nonlocal t
        n=len(physical)
        if req.method!="GET" or n>=2:raise RuntimeError("unexpected mocked request")
        status=code if n==0 else 200
        timeout=req.extensions.get("timeout",{}).get("read")
        physical.append({"fetch_index":len(logical)-1,"start_ms":t//MS,"read_timeout_ms":round(timeout*1000),"status":status})
        t+=20*MS
        if status!=200:
            return httpx2.Response(status,json={"error":{"message":"fixture","type":"fixture"}},headers={"retry-after-ms":str(hint)})
        return httpx2.Response(200,json={"id":"file_fixture","object":"vector_store.file","created_at":1,"status":"completed","usage_bytes":1,"vector_store_id":"vs_fixture","last_error":None})
    with patch.object(base,"time",timer),patch.object(retry,"time",timer):
        with openai.OpenAI(api_key="fictional",base_url="https://example.invalid/v1",max_retries=retries,
            http_client=httpx2.Client(transport=httpx2.MockTransport(handle),trust_env=False)) as client:
            def fetch(remaining):
                logical.append({"start_ms":t//MS,"remaining_ms":remaining//MS})
                try:
                    value=client.vector_stores.files.retrieve("file_fixture",vector_store_id="vs_fixture",timeout=remaining/1e9)
                    return ("done",value.id)
                finally:logical[-1]["end_ms"]=t//MS
            try:
                with rate_limit_retry_budget(.7) if scope else nullcontext():
                    r=poll_until(fetch,timeout_ns=700*MS,max_attempts=1,clock=clock,sleep=lambda ns:sleep(ns/1e9))
                status=r["status"]
            except openai.APIStatusError as e:status=f"http_{e.status_code}"
    return {"case":label,"status":status,"logical":logical,"physical":physical,"wait_ms":sleeps,"elapsed_ms":t//MS}
def main():
    rows=[case(*c) for c in CASES]
    print(json.dumps(rows,indent=2))
if __name__=="__main__":main()
