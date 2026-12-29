"""Offline actual SDK raw-response versus ordinary parsing, sync and async."""
import asyncio,json,sys
from pathlib import Path
import httpx2,openai
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from chat_json_body_receipt import review

def encoded(obj):return json.dumps(obj,separators=(",",":")).encode()
def envelope(choices):
    return {"object":"chat.completion","id":"fixture","model":"fixture","created":1,"choices":choices}
def choice(i=0,finish="stop",role="assistant"):
    return {"index":i,"finish_reason":finish,"message":{"role":role,"content":"synthetic"}}

def cases():
    good=envelope([choice()])
    return [
        ("valid",encoded(good),200,"application/json",1),
        ("valid_two",encoded(envelope([choice(1),choice(0)])),200,"application/json; charset=utf-8",2),
        ("valid_length",encoded(envelope([choice(finish="length")])),200,"application/json",1),
        ("blank",b"",200,"application/json",1),
        ("whitespace",b" \n\t",200,"application/json",1),
        ("cutoff",b'{"object":"chat.completion"',200,"application/json",1),
        ("error_only",encoded({"error":{"message":"fictional error"}}),200,"application/json",1),
        ("error_and_complete",encoded({**good,"error":None}),200,"application/json",1),
        ("empty_choices",encoded(envelope([])),200,"application/json",1),
        ("duplicate_index",encoded(envelope([choice(0),choice(0)])),200,"application/json",2),
        ("null_finish",encoded(envelope([choice(finish=None)])),200,"application/json",1),
        ("wrong_role",encoded(envelope([choice(role="user")])),200,"application/json",1),
        ("duplicate_key",encoded(good)[:-1]+b',"choices":[]}',200,"application/json",1),
        ("wrong_mime",encoded(good),200,"text/plain",1),
        ("error_status",encoded({"error":{"message":"fixture"}}),400,"application/json",1),
    ]
def classify(fn):
    try:
        result=fn()
        if type(result).__name__!="ChatCompletion":return type(result).__name__
        return "returned_completion" if isinstance(result.choices,list) and result.choices else "returned_without_choices"
    except Exception as error:return type(error).__name__
def row(name,mode,ordinary,admitted,calls):
    return {"case":name,"mode":mode,"ordinary":ordinary,"receipt":admitted["reason"],
            "qualified":admitted["envelope_qualified"],"requests":calls}

def sync():
    rows=[]
    for name,body,status,mime,n in cases():
        calls=[]
        def handle(req):
            calls.append(req.url.path);return httpx2.Response(status,content=body,headers={"content-type":mime})
        with httpx2.Client(transport=httpx2.MockTransport(handle)) as h,openai.OpenAI(api_key="fixture",
            base_url="https://example.invalid",http_client=h,max_retries=0) as c:
            args={"model":"fixture","messages":[{"role":"user","content":"fixture"}],"n":n}
            ordinary=classify(lambda:c.chat.completions.create(**args))
            try:
                raw=c.chat.completions.with_raw_response.create(**args)
                admission=review(raw.http_response.content,raw.status_code,raw.http_response.headers["content-type"],n)
                if admission["envelope_qualified"] and classify(raw.parse)!="returned_completion":
                    raise RuntimeError("qualified response did not parse")
            except openai.APIStatusError as err:
                admission=review(err.response.content,err.status_code,err.response.headers["content-type"],n)
        if len(calls)!=2:raise ValueError("unexpected requests")
        rows.append(row(name,"sync",ordinary,admission,len(calls)))
    return rows

async def asynchronous():
    rows=[]
    for name,body,status,mime,n in cases():
        calls=[]
        async def handle(req):
            calls.append(req.url.path);return httpx2.Response(status,content=body,headers={"content-type":mime})
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as h,openai.AsyncOpenAI(api_key="fixture",
            base_url="https://example.invalid",http_client=h,max_retries=0) as c:
            args={"model":"fixture","messages":[{"role":"user","content":"fixture"}],"n":n}
            try:result=await c.chat.completions.create(**args);ordinary=classify(lambda:result)
            except Exception as error:ordinary=type(error).__name__
            try:
                raw=await c.chat.completions.with_raw_response.create(**args)
                admission=review(raw.http_response.content,raw.status_code,raw.http_response.headers["content-type"],n)
                if admission["envelope_qualified"] and classify(raw.parse)!="returned_completion":
                    raise RuntimeError("qualified response did not parse")
            except openai.APIStatusError as err:
                admission=review(err.response.content,err.status_code,err.response.headers["content-type"],n)
        if len(calls)!=2:raise ValueError("unexpected requests")
        rows.append(row(name,"async",ordinary,admission,len(calls)))
    return rows

if __name__=="__main__":print(json.dumps({"openai":openai.__version__,"httpx2":httpx2.__version__,
    "cases":sync()+asyncio.run(asynchronous())},indent=2))
