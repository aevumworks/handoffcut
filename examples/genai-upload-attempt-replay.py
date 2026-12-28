"""Public files.upload offline via actual sync/async HTTPX2 mock transports."""
import asyncio
import hashlib
import io
import json
from unittest.mock import patch

import httpx2
from google import genai
from google.genai import _api_client,errors

PAYLOAD=b"abcdef"
# status, upload-session header, receiver's independently simulated commit
CASES={
 "direct":[(200,"active",True),(200,"final",True)],
 "terminated":[(503,None,False),(400,None,False),(400,None,False)],
 "active_error_rolled_back":[(503,"active",False),(200,"final",True)],
 "active_error_committed":[(503,"active",True),(200,"final",True)],
 "transient":[(503,None,False),(200,"active",True),(200,"final",True)],
 "client_error":[(400,None,False),(400,None,False),(400,None,False)],
 "final_error":[(200,"active",True),(503,"final",False)],
}
def run(name,async_mode,receipt=False):
    scenarios=CASES[name];trace=[];received={};starts=0;receiver_finalized=False
    def respond(req):
        nonlocal starts,receiver_finalized
        assert req.url.host=="127.0.0.1" and req.url.port==1
        cmd=req.headers.get("X-Goog-Upload-Command")
        if cmd=="start":
            starts+=1
            return httpx2.Response(200,headers={"X-Goog-Upload-URL":"http://127.0.0.1:1/mock"},json={})
        status,state,commits=scenarios[len(trace)]
        offset=int(req.headers["X-Goog-Upload-Offset"])
        assert req.content==PAYLOAD[offset:offset+3] and cmd in {"upload","upload, finalize"}
        trace.append({"command":cmd,"offset":offset,"size":len(req.content),"status":status,"upload_status":state})
        if status==200 and state=="final":receiver_finalized=True
        if commits:
            for index,b in enumerate(req.content,offset):received[index]=b
        headers={"X-Goog-Upload-Status":state} if state else {}
        data={"file":{"name":"files/mock"}} if status==200 else {"error":{"code":status,"message":"fixture-"+str(status),"status":"UNAVAILABLE" if status==503 else "INVALID_ARGUMENT"}}
        return httpx2.Response(status,headers=headers,json=data)
    async def aw(req):return respond(req)
    def sleep(*_):pass
    async def asleep(*_):pass
    def options(s,a):
        return {"base_url":"http://127.0.0.1:1","httpx_client":s,"httpx_async_client":a}
    with patch.object(_api_client,"CHUNK_SIZE",3),patch.object(_api_client.time,"sleep",sleep),patch.object(_api_client.asyncio,"sleep",asleep):
        if async_mode:
            async def go():
                async with httpx2.AsyncClient(transport=httpx2.MockTransport(aw)) as a:
                    with httpx2.Client(transport=httpx2.MockTransport(respond)) as s:
                        client=genai.Client(api_key="fictional",http_options=options(s,a))
                        try:
                            r=await client.aio.files.upload(file=io.BytesIO(PAYLOAD),config={"mime_type":"text/plain"})
                            assert r.name=="files/mock";return "success",None
                        except errors.APIError as e:return type(e).__name__,e.code
                        finally:await client.aio.aclose();client.close()
            outcome=asyncio.run(go())
        else:
            with httpx2.Client(transport=httpx2.MockTransport(respond)) as s:
                a=httpx2.AsyncClient(transport=httpx2.MockTransport(aw))
                client=genai.Client(api_key="fictional",http_options=options(s,a))
                try:
                    r=client.files.upload(file=io.BytesIO(PAYLOAD),config={"mime_type":"text/plain"})
                    assert r.name=="files/mock";outcome=("success",None)
                except errors.APIError as e:outcome=(type(e).__name__,e.code)
                finally:
                    client.close();asyncio.run(client.aio.aclose())
    assert starts==1 and len(trace)==len(scenarios)
    coverage=received==dict(enumerate(PAYLOAD));complete=len(received)
    if receipt:
        import sys
        from pathlib import Path
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        from upload_delivery_receipt import review
        spans=[]
        for i in sorted(received):
            if spans and spans[-1][0]+spans[-1][1]==i:spans[-1][1]+=1
            else:spans.append([i,1])
        sha=hashlib.sha256(bytes(received[i] for i in sorted(received))).hexdigest() if set(received)==set(range(len(PAYLOAD))) else None
        contract={"session":"fictional","size":len(PAYLOAD),"sha256":hashlib.sha256(PAYLOAD).hexdigest()}
        # Finalization is an explicit receiver-side observation in this fixture.
        # A permissive mock can claim finalized even when its coverage is wrong.
        obs={"session":"fictional","trace_complete":True,"attempts":trace,
             "outcome":"success" if outcome[0]=="success" else "error","reported_error":outcome[1],
             "receiver":{"session":"fictional","coverage_complete":True,"finalized":receiver_finalized,
                         "ranges":spans,"object_sha256":sha}}
        raw=json.dumps(contract,sort_keys=True).encode()
        result=review(raw,json.dumps(obs,sort_keys=True).encode(),hashlib.sha256(raw).hexdigest())
        assert result["matched"]==(coverage and outcome[0]=="success")
        return {k:result[k] for k in ("matched","receiver_bytes_exact","receiver_missing_bytes","reported_error_differs_from_first","violations")}
    return {"attempts":trace,"outcome":outcome[0],"reported_error":outcome[1],
            "receiver_byte_count":complete,"receiver_exact":coverage}
def replay():
    assert genai.__version__=="3.12.0" and httpx2.__version__=="2.18.2"
    results={}
    for name in CASES:
        s=run(name,False);a=run(name,True);assert s==a,(name,s,a)
        results[name]=s
    assert results["terminated"]["reported_error"]==400 and results["terminated"]["attempts"][0]["status"]==503
    bad=results["active_error_rolled_back"];good=results["active_error_committed"]
    assert bad["outcome"]==good["outcome"]=="success" and bad["attempts"]==good["attempts"]
    assert bad["receiver_byte_count"]==3 and not bad["receiver_exact"] and good["receiver_exact"]
    assert results["transient"]["receiver_exact"] and results["direct"]["receiver_exact"]
    return {"sdk":genai.__version__,"httpx2":httpx2.__version__,"native_calls":2*len(CASES),
            "fixture_sha256":hashlib.sha256(PAYLOAD).hexdigest(),"cases":results}
def receipt_replay():
    result={}
    for name in CASES:
        s=run(name,False,True);a=run(name,True,True);assert s==a
        result[name]=s
    assert result["active_error_rolled_back"]["receiver_missing_bytes"]==3
    assert result["terminated"]["reported_error_differs_from_first"]
    return {"sdk":genai.__version__,"native_calls":14,"cases":result}
if __name__=="__main__":
    import sys
    print(json.dumps(receipt_replay() if sys.argv[1:]==["--receipt"] else replay(),sort_keys=True,indent=2))
