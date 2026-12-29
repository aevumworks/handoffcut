"""Public SDK poll paths versus caller's stricter deadline; entirely offline."""
import asyncio
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import httpx2
import openai
from openai.lib import _vector_stores as helper
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from polling_deadline import poll_until
from poll_deadline_receipt import review

NS = 10**9
TIMEOUT = 5*NS
CASES = {
    "timely": [(1,"completed")],
    "late_response": [(6,"completed")],
    "pending_then_timely": [(1,"in_progress"),(1,"completed")],
    "pending_then_late": [(1,"in_progress"),(3,"completed")],
    "never_terminal": [(1,"in_progress")]*4,
    "failed_terminal": [(1,"failed")],
}
class Guard(Exception): pass

def payload(kind, status):
    out = {"id":"file_demo" if kind=="file" else "vsfb_demo",
           "created_at":1,"status":status,"vector_store_id":"vs_demo"}
    if kind=="file":
        return {**out,"object":"vector_store.file","usage_bytes":1,"last_error":None}
    return {**out,"object":"vector_store.files_batch","file_counts":{
        "cancelled":0,"completed":int(status=="completed"),"failed":int(status=="failed"),
        "in_progress":int(status=="in_progress"),"total":1}}

class Clock:
    def __init__(self, case, kind):
        self.script=CASES[case]; self.kind=kind; self.ns=0; self.trace=[]
    def now(self): return self.ns/NS
    def sleep(self, seconds): self.ns+=round(seconds*NS)
    def sleep_ns(self, ns): self.ns+=ns
    def handle(self, request):
        if request.method!="GET" or not request.url.path.startswith("/v1/vector_stores/vs_demo/"):
            raise AssertionError("unexpected mock request")
        if len(self.trace)>=len(self.script): raise Guard
        seconds,status=self.script[len(self.trace)]
        start=self.ns; self.ns+=seconds*NS
        budget=request.extensions.get("timeout",{}).get("read")
        self.trace.append({"start_ns":start,"end_ns":self.ns,
            "remaining_ns":round(budget*NS) if budget is not None else None,
            "state":{"in_progress":"pending","completed":"done","failed":"failed"}[status]})
        return httpx2.Response(200,json=payload(self.kind,status))

def run(case, kind, strict):
    c=Clock(case,kind)
    status="unknown"
    with openai.OpenAI(api_key="fictional",max_retries=0,timeout=60,
        http_client=httpx2.Client(transport=httpx2.MockTransport(c.handle))) as client:
        resource=client.vector_stores.files if kind=="file" else client.vector_stores.file_batches
        ident="file_demo" if kind=="file" else "vsfb_demo"
        try:
            if strict:
                def fetch(remaining):
                    obj=resource.retrieve(ident,vector_store_id="vs_demo",timeout=remaining/NS)
                    return {"in_progress":"pending","completed":"done","failed":"failed"}[obj.status],None
                result=poll_until(fetch,timeout_ns=TIMEOUT,initial_delay_ns=2*NS,
                    max_delay_ns=2*NS,clock=lambda:c.ns,sleep=c.sleep_ns)
                status=result["status"]
            else:
                opts={"vector_store_id":"vs_demo","poll_interval_ms":2000}
                if kind=="file":opts["max_wait_seconds"]=5
                with patch.object(helper,"time",SimpleNamespace(monotonic=c.now)),patch.object(resource,"_sleep",c.sleep):
                    obj=resource.poll(ident,**opts)
                status={"completed":"done","failed":"failed"}[obj.status]
        except Guard: status="external_guard"
        except TimeoutError: status="timeout"
    return assess(c,case,kind,"strict" if strict else "sdk_poll",status)


def assess(c,case,kind,path,status):
    identity=f"{case}:{kind}:{path}"
    contract={"operation_id":identity,"timeout_ns":TIMEOUT,
                    "max_attempts":8,"require_remaining_budget":True}
    observations={"operation_id":identity,"complete":True,"attempts":c.trace,
                      "terminal":{"status":status,"at_ns":c.ns}}
    raw=json.dumps(contract,sort_keys=True,separators=(",",":")).encode()
    trace=json.dumps(observations,sort_keys=True,separators=(",",":")).encode()
    result=review(raw,trace,hashlib.sha256(raw).hexdigest())
    return {"case":case,"kind":kind,"path":path,
            "status":status,"elapsed_ns":c.ns,"attempts":len(c.trace),
            "receipt_matched":result["matched"],"violations":result["violations"],
            "late_request_indexes":result["late_request_indexes"],
            "budget_violation_indexes":result["unqualified_budget_indexes"],
            "deadline_contract":contract,"observations":observations,
            "contract_sha256":result["contract_sha256"]}

async def run_async(case,kind):
    c=Clock(case,kind)
    async def handle(request): return c.handle(request)
    async def sleep(seconds): c.sleep(seconds)
    status="unknown"
    async with openai.AsyncOpenAI(api_key="fictional",max_retries=0,timeout=60,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handle))) as client:
        resource=client.vector_stores.files if kind=="file" else client.vector_stores.file_batches
        ident="file_demo" if kind=="file" else "vsfb_demo"
        try:
            opts={"vector_store_id":"vs_demo","poll_interval_ms":2000}
            if kind=="file":opts["max_wait_seconds"]=5
            with patch.object(helper,"time",SimpleNamespace(monotonic=c.now)),patch.object(resource,"_sleep",sleep):
                obj=await resource.poll(ident,**opts)
            status={"completed":"done","failed":"failed"}[obj.status]
        except Guard: status="external_guard"
        except TimeoutError: status="timeout"
    return assess(c,case,kind,"sdk_async_poll",status)


async def async_rows():
    return [await run_async(case,kind) for case in CASES for kind in ("file","batch")]


def trial():
    rows=[run(case,kind,strict) for case in CASES for kind in ("file","batch") for strict in (False,True)]
    rows+=asyncio.run(async_rows())
    strict=[row for row in rows if row["path"]=="strict"]
    if not all(row["receipt_matched"] for row in strict):
        raise AssertionError(strict)
    for row in rows:
        if row["case"]=="late_response" and row["path"]!="strict":
            if row["status"]!="done" or "late_terminal_acceptance" not in row["violations"]:
                raise AssertionError(row)
    for row in rows:
        if row["case"]=="never_terminal" and row["path"]!="strict":
            if row["kind"]=="batch" and (row["status"]!="external_guard" or row["late_request_indexes"]!=[2,3]):
                raise AssertionError(row)
            if row["kind"]=="file" and (row["status"]!="timeout" or row["late_request_indexes"]):
                raise AssertionError(row)
    return {"rows":rows,"sdk":openai.__version__,"httpx2":httpx2.__version__,
            "mock_transport_only":True,"live_requests":0,"real_sleeps":0}

if __name__=="__main__":
    print(json.dumps(trial(),indent=2,sort_keys=True))
