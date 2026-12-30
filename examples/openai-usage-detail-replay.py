"""Real OpenAI SDK parsing plus independently captured fictional usage counts."""
import asyncio,copy,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from usage_detail_receipt import review
import openai,httpx2

def encoded(obj):return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()
IDENTITY={"id":"fixture","model":"fixture"}
def cases():
    good={**IDENTITY,"object":"chat.completion","created":1,"choices":[{"index":0,"message":{"role":"assistant","content":"Fictional"},"finish_reason":"stop"}],
          "usage":{"prompt_tokens":100,"completion_tokens":20,"total_tokens":120,
                   "prompt_tokens_details":{"cached_tokens":40},"completion_tokens_details":{"reasoning_tokens":10}}}
    rows=[("valid",good,0)]
    def add(name,change,status):
        b=copy.deepcopy(good);change(b);rows.append((name,b,status))
    add("zero_details",lambda b:b["usage"].update(prompt_tokens_details={"cached_tokens":0},completion_tokens_details={"reasoning_tokens":0}),0)
    add("cached_missing",lambda b:b["usage"]["prompt_tokens_details"].pop("cached_tokens"),2)
    add("reasoning_null",lambda b:b["usage"]["completion_tokens_details"].update(reasoning_tokens=None),2)
    add("missing_detail_object",lambda b:b["usage"].pop("prompt_tokens_details"),2)
    add("null_detail_object",lambda b:b["usage"].update(completion_tokens_details=None),2)
    add("cached_over",lambda b:b["usage"]["prompt_tokens_details"].update(cached_tokens=101),1)
    add("reasoning_over",lambda b:b["usage"]["completion_tokens_details"].update(reasoning_tokens=21),1)
    add("total_mismatch",lambda b:b["usage"].update(total_tokens=119),1)
    add("negative",lambda b:b["usage"]["prompt_tokens_details"].update(cached_tokens=-1),1)
    add("bool",lambda b:b["usage"]["prompt_tokens_details"].update(cached_tokens=True),1)
    add("string",lambda b:b["usage"]["prompt_tokens_details"].update(cached_tokens="40"),1)
    add("wrong_identity",lambda b:b.update(id="other"),1)
    add("missing_usage",lambda b:b.pop("usage"),2)
    add("null_usage",lambda b:b.update(usage=None),2)
    return rows
def report(name,mode,raw,calls,expected):
    p=encoded(IDENTITY);r=review(p,raw.http_response.content,hashlib.sha256(p).hexdigest())
    try:
        parsed=raw.parse()
        ordinary="text_returned" if parsed.choices[0].message.content=="Fictional" else "other"
        usage=parsed.usage
        # Record actual parsed selected fields, but qualification is from raw bytes.
        details=None if usage is None else {k:getattr(usage,k) for k in ("prompt_tokens","completion_tokens","total_tokens")}
    except Exception as e:ordinary=type(e).__name__;details=None
    if len(calls)!=1 or r["exit"]!=expected:raise ValueError("native fixture mismatch")
    return {"case":name,"mode":mode,"ordinary":ordinary,"receipt_exit":r["exit"],"changed":r["changed"],
            "unavailable":r["unavailable"],"observed_counts":r["observed_counts"],"sdk_totals":details}
def sync():
    rows=[]
    for name,body,expected in cases():
        calls=[]
        def handle(req):
            calls.append(req.url.path);return httpx2.Response(200,content=encoded(body),headers={"content-type":"application/json"})
        with httpx2.Client(transport=httpx2.MockTransport(handle)) as h,openai.OpenAI(api_key="fixture",base_url="https://example.invalid",http_client=h,max_retries=0) as c:
            raw=c.chat.completions.with_raw_response.create(model="fixture",messages=[{"role":"user","content":"fixture"}])
            rows.append(report(name,"sync",raw,calls,expected))
    return rows
async def asynchronous():
    rows=[]
    for name,body,expected in cases():
        calls=[]
        async def handle(req):
            calls.append(req.url.path);return httpx2.Response(200,content=encoded(body),headers={"content-type":"application/json"})
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as h,openai.AsyncOpenAI(api_key="fixture",base_url="https://example.invalid",http_client=h,max_retries=0) as c:
            raw=await c.chat.completions.with_raw_response.create(model="fixture",messages=[{"role":"user","content":"fixture"}])
            rows.append(report(name,"async",raw,calls,expected))
    return rows
if __name__=="__main__":
    rows=sync()+asyncio.run(asynchronous())
    print(json.dumps({"openai":openai.__version__,"httpx2":httpx2.__version__,"rows":rows,
                      "requests":len(rows),"text_returned_but_not_qualified":sum(x["ordinary"]=="text_returned" and x["receipt_exit"]!=0 for x in rows)},indent=2,sort_keys=True))
