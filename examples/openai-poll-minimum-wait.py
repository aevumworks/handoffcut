"""Actual public retrieval through a cooperative deadline and caller pacing policy."""
import hashlib,json,sys
from pathlib import Path
import openai,httpx2
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from polling_deadline import poll_until
from poll_deadline_receipt import review
NS=1_000_000
CASES={
    "rising":(1500,[100,600,200],False),
    "decreasing":(1500,[600,100,100],False),
    "deadline_cut":(700,[100,600,200],False),
    "early_sleep":(1500,[100,600,200],True),
    "constant":(1500,[100,100,100],False),
}
def raw(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def trial(case,kind,guard):
    duration,hints,short=CASES[case];t=0;seen=[];sleeps=[]
    def handle(req):
        nonlocal t
        i=len(seen)
        if req.method!="GET" or i>=4:raise RuntimeError("unexpected request")
        status="in_progress" if i<3 else "completed"
        hint=hints[i] if i<3 else None
        start=t;t+=20*NS
        budget=req.extensions.get("timeout",{}).get("read")
        seen.append({"start_ns":start,"end_ns":t,"remaining_ns":round(budget*1e9),
                     "state":"pending" if i<3 else "done","hint_ms":hint})
        body={"id":"fixture","created_at":1,"vector_store_id":"vs_fixture","status":status}
        if kind=="file":body.update(object="vector_store.file",usage_bytes=10,last_error=None)
        else:body.update(object="vector_store.files_batch",file_counts={"in_progress":int(i<3),"completed":int(i==3),"failed":0,"cancelled":0,"total":1})
        return httpx2.Response(200,json=body,headers={"openai-poll-after-ms":str(hint)} if hint is not None else {})
    def sleep(ns):
        nonlocal t
        step=min(ns,100*NS) if short else ns
        sleeps.append(step);t+=step
    with openai.OpenAI(api_key="fixture",base_url="https://example.invalid/v1",max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handle),trust_env=False)) as client:
        res=client.vector_stores.files if kind=="file" else client.vector_stores.file_batches
        def fetch(remaining):
            resp=res.with_raw_response.retrieve("fixture",vector_store_id="vs_fixture",timeout=remaining/1e9)
            obj=resp.parse();h=resp.headers.get("openai-poll-after-ms")
            return ("pending" if obj.status=="in_progress" else "done",int(h)*NS if h is not None else None)
        kw={"minimum_wait_ns":lambda h:h} if guard else {}
        result=poll_until(fetch,timeout_ns=duration*NS,initial_delay_ns=200*NS,max_delay_ns=200*NS,
                          clock=lambda:t,sleep=sleep,**kw)
    violations=[]
    for i in range(1,len(seen)):
        prev=seen[i-1]
        required=max(200,prev["hint_ms"])*NS
        if seen[i]["start_ns"]<prev["end_ns"]+required:violations.append(i)
    identity=f"{case}:{kind}:{guard}"
    p={"operation_id":identity,"timeout_ns":duration*NS,"max_attempts":10000,"require_remaining_budget":True}
    obs={"operation_id":identity,"complete":True,"terminal":{"status":result["status"],"at_ns":t},
         "attempts":[{k:v for k,v in r.items() if k!="hint_ms"} for r in seen]}
    deadline=review(raw(p),raw(obs),hashlib.sha256(raw(p)).hexdigest())
    if not deadline["matched"]:raise RuntimeError(deadline)
    if guard and violations:raise RuntimeError("guard admitted early")
    return {"case":case,"kind":kind,"guard":guard,"status":result["status"],"time_ms":t//NS,
        "starts_ms":[r["start_ns"]//NS for r in seen],"hints_ms":[r["hint_ms"] for r in seen],
        "early_indexes":violations,"deadline_matched":deadline["matched"],"sleep_calls":len(sleeps),
        "deadline_contract":p,"observations":obs,"contract_sha256":deadline["contract_sha256"]}
def main():
    rows=[trial(case,kind,guard) for case in CASES for kind in ("file","batch") for guard in (False,True)]
    for r in rows:
        if r["guard"] and r["case"]=="deadline_cut" and r["status"]!="timeout":raise RuntimeError(r)
        if not r["guard"] and r["case"] in ("rising","decreasing","deadline_cut","early_sleep") and not r["early_indexes"]:raise RuntimeError(r)
        if r["case"]=="constant" and r["early_indexes"]:raise RuntimeError(r)
    print(json.dumps({"sdk":openai.__version__,"httpx2":httpx2.__version__,"mock_calls":len(rows),
        "mock_requests":sum(len(r["starts_ms"]) for r in rows),"rows":rows},indent=2))
if __name__=="__main__":main()
