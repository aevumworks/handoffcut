"""Real OpenAI Python SDK retry behavior with a closed mock receiver, no API."""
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
BODY=b'{"model":"fixture","messages":[{"role":"user","content":"Record v2"}]}'
APPROVED={"authority":"mock-sdk-receiver","operation":"demo-retry","target":"approved",
          "payloadSha256":hashlib.sha256(BODY).hexdigest()}
RESPONSE={"id":"fixture","object":"chat.completion","created":1,"model":"fixture",
          "choices":[{"index":0,"message":{"role":"assistant","content":"ok"},"finish_reason":"stop"}]}
CASES={
    # status sequence; whether first error commits; SDK retry limit override;
    # server retry veto; receiver enforces explicit local replay key.
    "direct":([200],False,None,False,False),
    "committed_error_then_success":([500,200],True,None,False,False),
    "rollback_error_then_success":([500,200],False,None,False,False),
    "committed_error_no_retry":([500],True,0,False,False),
    "rolled_back_error_no_retry":([500],False,0,False,False),
    "committed_error_server_veto":([500],True,None,True,False),
    "committed_rate_limit_then_success":([429,200],True,None,False,False),
    "all_attempts_commit_then_error":([500,500,500],True,None,False,False),
    "explicit_key_receiver_deduplicates":([500,200],True,None,False,True),
}


def gate(path,rows):
    contract=path.with_suffix(".json")
    contract.write_text(json.dumps(APPROVED),encoding="utf8")
    pin=hashlib.sha256(contract.read_bytes()).hexdigest()
    export={"complete":True,"operation":APPROVED["operation"],"effects":[
        {"authority":APPROVED["authority"],"operation":APPROVED["operation"],
         "effectId":str(i),"target":target,"payloadSha256":hashlib.sha256(payload).hexdigest()}
        for i,target,payload in rows]}
    r=subprocess.run(["node",str(ROOT/"cli.mjs"),"delivery-gate",str(contract),"-",
                      "--require-contract-sha256",pin],input=json.dumps(export),text=True,
                     capture_output=True,timeout=15)
    result=json.loads(r.stdout)
    assert r.returncode==int(result["exactlyOnce"]!="yes") and result["distinctEffects"]==len(rows)
    return {key:result[key] for key in ("exactlyOnce","atLeastOnce")}


def run_case(path,config,asynchronous):
    statuses,commit_error,limit,veto,dedupe=config
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE effects(id INTEGER PRIMARY KEY,target TEXT,payload BLOB,replay_key TEXT UNIQUE)")
        db.commit()
    requests=[]
    def handler(request):
        assert request.url.host=="127.0.0.1" and request.url.port==1
        assert request.method=="POST" and request.url.path=="/v1/chat/completions"
        n=len(requests)
        assert n<len(statuses) and request.content==BODY
        key=request.headers.get("Idempotency-Key")
        assert key==("fictional-key" if dedupe else None)
        retry_count=request.headers.get("x-stainless-retry-count")
        assert retry_count==str(n)
        status=statuses[n]
        requests.append({"retry_count":int(retry_count),"body_matches":True,
                         "explicit_key_present":key is not None,"status":status})
        with closing(sqlite3.connect(path)) as db:
            if dedupe:
                prior=db.execute("SELECT target,payload FROM effects WHERE replay_key=?",(key,)).fetchone()
                if prior is not None:
                    assert prior==("approved",request.content)
                else:
                    db.execute("INSERT INTO effects(target,payload,replay_key) VALUES(?,?,?)",
                               ("approved",request.content,key))
            else:
                db.execute("INSERT INTO effects(target,payload) VALUES(?,?)",("approved",request.content))
            if status==200 or commit_error:db.commit()
            else:db.rollback()
        headers={"retry-after-ms":"1"}
        if veto:headers["x-should-retry"]="false"
        return httpx2.Response(status,json=RESPONSE if status==200 else {"error":{"message":"fixture error"}},headers=headers)
    options={"api_key":"synthetic-no-api","base_url":"http://127.0.0.1:1/v1"}
    if limit is not None:options["max_retries"]=limit
    if dedupe:options["default_headers"]={"Idempotency-Key":"fictional-key"}
    def result(call):
        assert call.choices[0].message.content=="ok"
        return {"result":"success","status":200}
    if asynchronous:
        async def go():
            async def handle(request):return handler(request)
            async with openai.AsyncOpenAI(**options,http_client=httpx2.AsyncClient(
                    transport=httpx2.MockTransport(handle),trust_env=False)) as client:
                try:return result(await client.chat.completions.create(model="fixture",messages=[{"role":"user","content":"Record v2"}]))
                except openai.APIStatusError as exc:return {"result":"error","status":exc.status_code}
        observation=asyncio.run(go())
    else:
        with openai.OpenAI(**options,http_client=httpx2.Client(
                transport=httpx2.MockTransport(handler),trust_env=False)) as client:
            try:observation=result(client.chat.completions.create(model="fixture",messages=[{"role":"user","content":"Record v2"}]))
            except openai.APIStatusError as exc:observation={"result":"error","status":exc.status_code}
    # Separate settled receiver connection after the SDK and transport close.
    with closing(sqlite3.connect(path)) as db:
        rows=db.execute("SELECT id,target,payload FROM effects ORDER BY id").fetchall()
    return {**observation,"requests":requests,"committed_rows":len(rows),"receipt":gate(path,rows)}


def replay():
    assert openai.__version__=="3.76.1" and httpx2.__version__=="2.18.2"
    expected={
        "direct":("success",200,1,1,"yes"),
        "committed_error_then_success":("success",200,2,2,"no"),
        "rollback_error_then_success":("success",200,2,1,"yes"),
        "committed_error_no_retry":("error",500,1,1,"yes"),
        "rolled_back_error_no_retry":("error",500,1,0,"no"),
        "committed_error_server_veto":("error",500,1,1,"yes"),
        "committed_rate_limit_then_success":("success",200,2,2,"no"),
        "all_attempts_commit_then_error":("error",500,3,3,"no"),
        "explicit_key_receiver_deduplicates":("success",200,2,1,"yes"),
    }
    with TemporaryDirectory() as tmp:
        result={}
        for mode in ("sync","async"):
            result[mode]={name:run_case(Path(tmp)/(mode+"-"+name+".db"),case,mode=="async")
                          for name,case in CASES.items()}
            for name,row in result[mode].items():
                got=(row["result"],row["status"],len(row["requests"]),row["committed_rows"],row["receipt"]["exactlyOnce"])
                assert got==expected[name],(name,got)
                assert row["receipt"]["atLeastOnce"]==("yes" if row["committed_rows"] else "no")
        assert result["sync"]==result["async"]
    return {"openai":openai.__version__,"httpx2":httpx2.__version__,"cases":result["sync"],"sync_async_exact_match":True}

if __name__=="__main__":print(json.dumps(replay(),indent=2,sort_keys=True))
