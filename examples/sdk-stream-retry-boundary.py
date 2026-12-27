"""Public SDK stream retry boundary, projected choice finish and settled effect."""
import asyncio
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

import httpx2
import openai

ROOT=Path(__file__).resolve().parents[1]
BODY=b'{"model":"fixture","stream":true,"messages":[{"role":"user","content":"Record v2"}]}'
APPROVED={"authority":"mock-stream-receiver","operation":"demo-stream","target":"approved",
          "payloadSha256":hashlib.sha256(BODY).hexdigest()}
def chunk(delta,reason):
    body={"id":"fixture","object":"chat.completion.chunk","created":1,"model":"fixture",
          "choices":[{"index":0,"delta":delta,"finish_reason":reason}]}
    return ("data: "+json.dumps(body,separators=(",",":"))+"\n\n").encode()
CONTENT=chunk({"role":"assistant","content":"ok"},None)
FINISH=chunk({},"stop")
DONE=b"data: [DONE]\n\n"

CASES={
    # first attempt transport/final stream event sequence, commit first, retries limit
    "complete":("full",True,None),
    "preheader_commit_then_retry":("preheader",True,None),
    "preheader_rollback_then_retry":("preheader",False,None),
    "preheader_commit_no_retry":("preheader",True,0),
    "body_error_before_content":("empty_error",True,None),
    "body_error_after_content":("partial_error",True,None),
    "body_error_after_content_rollback":("partial_error",False,None),
    "body_error_after_finish":("finish_error",True,None),
    "clean_eof_no_finish":("partial_eof",True,None),
    "full_stream_rollback":("full",False,None),
}


def spec(mode):
    return {
        "full":([CONTENT,FINISH,DONE],False),
        "empty_error":([],True),
        "partial_error":([CONTENT],True),
        "finish_error":([CONTENT,FINISH],True),
        "partial_eof":([CONTENT],False),
    }[mode]


class SyncStream(httpx2.SyncByteStream):
    def __init__(self,mode,request):self.mode=mode;self.request=request
    def __iter__(self):
        parts,fail=spec(self.mode)
        yield from parts
        if fail:raise httpx2.ReadError("fictional read interrupted",request=self.request)


class AsyncStream(httpx2.AsyncByteStream):
    def __init__(self,mode,request):self.mode=mode;self.request=request
    async def __aiter__(self):
        parts,fail=spec(self.mode)
        for part in parts:yield part
        if fail:raise httpx2.ReadError("fictional read interrupted",request=self.request)


def receipt(path,rows,events,lifecycle,request_digest):
    contract=path.with_suffix(".approved.json")
    contract.write_text(json.dumps(APPROVED),encoding="utf8")
    pin=hashlib.sha256(contract.read_bytes()).hexdigest()
    export={"complete":True,"operation":APPROVED["operation"],"effects":[
        {"authority":APPROVED["authority"],"operation":APPROVED["operation"],
         "effectId":str(i),"target":"approved","payloadSha256":hashlib.sha256(payload).hexdigest()}
        for i,payload in rows]}
    run=subprocess.run(["node",str(ROOT/"cli.mjs"),"delivery-gate",str(contract),"-",
                        "--require-contract-sha256",pin],input=json.dumps(export),text=True,
                       capture_output=True,timeout=15)
    gate=json.loads(run.stdout)
    assert run.returncode==int(gate["exactlyOnce"]!="yes") and gate["distinctEffects"]==len(rows)
    obs=path.with_suffix(".choice.json")
    obs.write_text(json.dumps({"expected_choices":1,"events":events}),encoding="utf8")
    run=subprocess.run(["node",str(ROOT/"choice-receipt.mjs"),str(obs)],text=True,capture_output=True,timeout=15)
    c=json.loads(run.stdout);assert run.returncode==int(not c["matches_one_finish_contract"])
    combined_contract=path.with_suffix(".combined.json")
    combined_contract.write_text(json.dumps({"stream":{"operation":APPROVED["operation"],
        "requestSha256":APPROVED["payloadSha256"],"expectedChoices":1},"receiver":APPROVED}),encoding="utf8")
    combined_pin=hashlib.sha256(combined_contract.read_bytes()).hexdigest()
    observation=path.with_suffix(".stream.json")
    observation.write_text(json.dumps({"operation":APPROVED["operation"],"requestSha256":request_digest,
        "lifecycle":lifecycle,"events":events}),encoding="utf8")
    run=subprocess.run(["node",str(ROOT/"cli.mjs"),"stream-settlement-gate",str(combined_contract),
                        str(observation),"-","--require-contract-sha256",combined_pin],
                       input=json.dumps(export),text=True,capture_output=True,timeout=15)
    result=json.loads(run.stdout)
    assert run.returncode==int(not result["matched"])
    assert result["streamBindingMatched"] and not result["wireTerminationVerified"]
    assert result["allStop"]==c["all_stop"] and result["receiver"]["exactlyOnce"]==gate["exactlyOnce"]
    assert result["matched"]==(lifecycle=="iteration_returned" and c["all_stop"] and gate["exactlyOnce"]=="yes")
    return {"exactlyOnce":gate["exactlyOnce"],"atLeastOnce":gate["atLeastOnce"],"all_stop":c["all_stop"],
            "combinedMatched":result["matched"]}


def run_case(path,config,asynchronous):
    mode,commit_first,limit=config
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE effects(id INTEGER PRIMARY KEY,payload BLOB)")
        db.commit()
    requests=[];events=[];content=[];opened=False;request_digests=set()
    def handler(request):
        assert str(request.url)=="http://127.0.0.1:1/v1/chat/completions"
        assert request.method=="POST" and request.content==BODY
        request_digests.add(hashlib.sha256(request.content).hexdigest())
        n=len(requests);assert n<=1 and request.headers.get("x-stainless-retry-count")==str(n)
        selected=mode if n==0 else "full"
        requests.append({"retry_count":n,"response_phase":selected})
        with closing(sqlite3.connect(path)) as db:
            db.execute("INSERT INTO effects(payload) VALUES(?)",(request.content,))
            if commit_first or n:db.commit()
            else:db.rollback()
        if selected=="preheader":
            raise httpx2.ReadError("fictional preheader read interrupted",request=request)
        stream=AsyncStream(selected,request) if asynchronous else SyncStream(selected,request)
        return httpx2.Response(200,headers={"Content-Type":"text/event-stream"},stream=stream)
    options={"api_key":"synthetic-no-api","base_url":"http://127.0.0.1:1/v1"}
    if limit is not None:options["max_retries"]=limit
    # The pinned SDK applies its real default retry behavior in this fixture.
    def record(item):
        for c in item.choices:
            events.append({"index":c.index,"finish_reason":c.finish_reason})
            if c.delta.content:content.append(c.delta.content)
    args={"model":"fixture","messages":[{"role":"user","content":"Record v2"}],"stream":True}
    if asynchronous:
        async def go():
            nonlocal opened
            async def handle(request):return handler(request)
            async with openai.AsyncOpenAI(**options,http_client=httpx2.AsyncClient(
                    transport=httpx2.MockTransport(handle),trust_env=False)) as client:
                try:
                    stream=await client.chat.completions.create(**args);opened=True
                    async with stream:
                        async for item in stream:record(item)
                    return None
                except (openai.APIConnectionError,httpx2.ReadError) as exc:return type(exc).__name__
        error=asyncio.run(go())
    else:
        with openai.OpenAI(**options,http_client=httpx2.Client(
                transport=httpx2.MockTransport(handler),trust_env=False)) as client:
            try:
                stream=client.chat.completions.create(**args);opened=True
                with stream:
                    for item in stream:record(item)
                error=None
            except (openai.APIConnectionError,httpx2.ReadError) as exc:error=type(exc).__name__
    with closing(sqlite3.connect(path)) as db:
        rows=db.execute("SELECT id,payload FROM effects ORDER BY id").fetchall()
    assert len(request_digests)==1
    lifecycle="not_opened" if not opened else ("iteration_failed" if error else "iteration_returned")
    return {"stream_opened":opened,"error":error,"requests":requests,"content_chars":len("".join(content)),
            "committed_rows":len(rows),"receipt":receipt(path,rows,events,lifecycle,next(iter(request_digests)))}


def replay():
    assert openai.__version__=="3.76.1" and httpx2.__version__=="2.18.2"
    expected={
        # stream opened, error, attempts, characters, committed, terminal, exactly once
        "complete":(True,None,1,2,1,True,"yes"),
        "preheader_commit_then_retry":(True,None,2,2,2,True,"no"),
        "preheader_rollback_then_retry":(True,None,2,2,1,True,"yes"),
        "preheader_commit_no_retry":(False,"APIConnectionError",1,0,1,False,"yes"),
        "body_error_before_content":(True,"APIConnectionError",1,0,1,False,"yes"),
        "body_error_after_content":(True,"APIConnectionError",1,2,1,False,"yes"),
        "body_error_after_content_rollback":(True,"APIConnectionError",1,2,0,False,"no"),
        "body_error_after_finish":(True,"APIConnectionError",1,2,1,True,"yes"),
        "clean_eof_no_finish":(True,None,1,2,1,False,"yes"),
        "full_stream_rollback":(True,None,1,2,0,True,"no"),
    }
    with TemporaryDirectory() as tmp:
        outcomes={}
        for mode in ("sync","async"):
            outcomes[mode]={name:run_case(Path(tmp)/(mode+"-"+name+".db"),x,mode=="async") for name,x in CASES.items()}
            for name,r in outcomes[mode].items():
                got=(r["stream_opened"],r["error"],len(r["requests"]),r["content_chars"],
                     r["committed_rows"],r["receipt"]["all_stop"],r["receipt"]["exactlyOnce"])
                assert got==expected[name],(name,got)
                assert r["receipt"]["combinedMatched"]==(name in ("complete","preheader_rollback_then_retry"))
        assert outcomes["sync"]==outcomes["async"]
    return {"openai":openai.__version__,"httpx2":httpx2.__version__,"cases":outcomes["sync"],
            "sync_async_exact_match":True}

if __name__=="__main__":print(json.dumps(replay(),indent=2,sort_keys=True))
