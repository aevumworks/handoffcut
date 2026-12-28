"""Real aiohttp path against isolated loopback HTTP and a fictional receiver."""
import asyncio
import hashlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import importlib.util
import io
import json
from pathlib import Path
import threading
import sys
from unittest.mock import patch

import aiohttp
import httpx2
from google import genai
from google.genai import _api_client,errors

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("native_fixture",ROOT/"genai-upload-attempt-replay.py")
fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
PAYLOAD=fixture.PAYLOAD
sys.path.insert(0,str(ROOT.parent))
from upload_delivery_receipt import review

def run(name):
    scenarios=fixture.CASES[name];trace=[];received={};starts=0;failure=[];finalized=False
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            nonlocal starts,finalized
            try:
                n=int(self.headers["Content-Length"]);assert 0<=n<=4096
                content=self.rfile.read(n)
                cmd=self.headers.get("X-Goog-Upload-Command")
                if cmd=="start":
                    starts+=1;status=200;headers={"X-Goog-Upload-URL":base+"/mock"};data={}
                else:
                    assert self.path=="/mock"
                    status,state,commits=scenarios[len(trace)]
                    offset=int(self.headers["X-Goog-Upload-Offset"])
                    assert content==PAYLOAD[offset:offset+3] and cmd in {"upload","upload, finalize"}
                    trace.append({"command":cmd,"offset":offset,"size":len(content),"status":status,"upload_status":state})
                    if status==200 and state=="final":finalized=True
                    if commits:
                        for i,b in enumerate(content,offset):received[i]=b
                    headers={"X-Goog-Upload-Status":state} if state else {}
                    data={"file":{"name":"files/mock"}} if status==200 else {"error":{"code":status,"message":"fixture-"+str(status),"status":"UNAVAILABLE" if status==503 else "INVALID_ARGUMENT"}}
                raw=json.dumps(data).encode()
                self.send_response(status);self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(raw)))
                for key,value in headers.items():self.send_header(key,value)
                self.end_headers();self.wfile.write(raw)
            except Exception as e:
                failure.append(type(e).__name__);self.send_error(500)
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        base=f"http://127.0.0.1:{server.server_port}"
        thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":0.01},daemon=True);thread.start()
        async def no_sleep(*_):pass
        async def go():
            # Fail closed if the SDK chooses HTTPX instead of the explicitly supplied aiohttp session.
            def forbidden(_):raise AssertionError("unexpected HTTPX transport")
            with httpx2.Client(transport=httpx2.MockTransport(forbidden),trust_env=False) as s:
                async with aiohttp.ClientSession(trust_env=False,timeout=aiohttp.ClientTimeout(total=10)) as session:
                    client=genai.Client(api_key="fictional",http_options={"base_url":base,"aiohttp_client":session,"httpx_client":s,"async_client_args":{"trust_env":False}})
                    try:
                        assert client._api_client._use_aiohttp()
                        async def forbid_async(*args,**kwargs):raise AssertionError("unexpected HTTPX transport")
                        with patch.object(client._api_client._async_httpx_client,"request",forbid_async):
                            r=await client.aio.files.upload(file=io.BytesIO(PAYLOAD),config={"mime_type":"text/plain"})
                        assert r.name=="files/mock";return "success",None
                    except errors.APIError as e:return type(e).__name__,e.code
                    finally:await client.aio.aclose();client.close()
        try:
            with patch.object(_api_client,"CHUNK_SIZE",3),patch.object(_api_client.asyncio,"sleep",no_sleep):
                outcome=asyncio.run(go())
        finally:server.shutdown();thread.join(timeout=3)
        assert not thread.is_alive()
    assert not failure and starts==1 and len(trace)==len(scenarios),(failure,starts,trace)
    exact=received==dict(enumerate(PAYLOAD))
    spans=[]
    for i in sorted(received):
        if spans and spans[-1][0]+spans[-1][1]==i:spans[-1][1]+=1
        else:spans.append([i,1])
    sha=hashlib.sha256(bytes(received[i] for i in sorted(received))).hexdigest() if set(received)==set(range(len(PAYLOAD))) else None
    contract={"session":"fictional","size":len(PAYLOAD),"sha256":hashlib.sha256(PAYLOAD).hexdigest()}
    obs={"session":"fictional","trace_complete":True,"attempts":trace,
         "outcome":"success" if outcome[0]=="success" else "error","reported_error":outcome[1],
         "receiver":{"session":"fictional","coverage_complete":True,"finalized":finalized,
                     "ranges":spans,"object_sha256":sha}}
    raw=json.dumps(contract,sort_keys=True).encode()
    r=review(raw,json.dumps(obs,sort_keys=True).encode(),hashlib.sha256(raw).hexdigest())
    receipt={k:r[k] for k in ("matched","receiver_bytes_exact","receiver_missing_bytes","reported_error_differs_from_first","violations")}
    return ({"attempts":trace,"outcome":outcome[0],"reported_error":outcome[1],
             "receiver_byte_count":len(received),"receiver_exact":exact},receipt)
def replay():
    assert genai.__version__=="3.12.0" and aiohttp.__version__=="3.14.5"
    paired={name:run(name) for name in fixture.CASES}
    cases={name:x[0] for name,x in paired.items()};receipts={name:x[1] for name,x in paired.items()}
    expected=json.loads((ROOT/"genai-upload-attempt-observed.json").read_text())
    assert cases==expected["cases"],(cases,expected["cases"])
    expected_receipt=json.loads((ROOT/"genai-upload-receipt-observed.json").read_text())["cases"]
    assert receipts==expected_receipt
    return {"sdk":genai.__version__,"aiohttp":aiohttp.__version__,"calls":len(cases),
            "matches_both_httpx_paths":True,"cases":cases,"receipt":receipts}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
