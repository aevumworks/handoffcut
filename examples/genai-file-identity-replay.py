"""Actual Gemini metadata GETs on a fictional mock transport; no mutation or live API."""
import asyncio
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import httpx2
from google import genai
from google.genai import types
from gemini_file_identity_receipt import check

CASES = [
 ("bare","files/123-456","123-456",None,True,True),
 ("canonical","files/123-456","files/123-456",None,True,True),
 ("plain_uri","files/receipt123","https://generativelanguage.googleapis.com/v1beta/files/receipt123",None,True,True),
 ("dash_uri","files/123-456","https://generativelanguage.googleapis.com/v1beta/files/123-456",None,False,False),
 ("multi_dash_uri","files/report-final-7","https://generativelanguage.googleapis.com/v1beta/files/report-final-7",None,False,False),
 ("wrong_response","files/123-456","files/123-456","files/123",True,False),
 ("correct_response_wrong_route","files/123-456","https://generativelanguage.googleapis.com/v1beta/files/123-456","files/123-456",False,True),
]

async def trial(case,mode):
    label,approved,source,override,route_match,return_match=case
    requests=[]
    def receive(req):
        if req.url.host!="fixture.invalid" or req.method!="GET":
            raise RuntimeError("unexpected fixture transport")
        path=req.url.path
        requests.append((req.method,path))
        returned=override or "files/"+path.rsplit("/",1)[1]
        return httpx2.Response(200,json={"name":returned,"displayName":"fictional receipt"})
    async def receive_async(req):return receive(req)
    client=genai.Client(api_key="fixture",http_options=types.HttpOptions(
        base_url="https://fixture.invalid",api_version="v1beta",
        httpx_client=httpx2.Client(transport=httpx2.MockTransport(receive),trust_env=False),
        httpx_async_client=httpx2.AsyncClient(transport=httpx2.MockTransport(receive_async),trust_env=False)))
    try:
        file=client.files.get(name=source) if mode=="sync" else await client.aio.files.get(name=source)
    finally:
        client.close()
        await client.aio.aclose()
    if len(requests)!=1:raise RuntimeError("unexpected request count")
    review=check(approved,*requests[0],file.name)
    if review!={"request_route_matches":route_match,"returned_identity_matches":return_match,"matched":route_match and return_match}:
        raise RuntimeError("unexpected fixture receipt "+label)
    return {"case":label,"mode":mode,"sdk_get_completed":True,**review}

async def main():
    if genai.__version__!="3.12.0" or httpx2.__version__!="2.18.2":raise RuntimeError("SDK version mismatch")
    rows=[await trial(c,m) for c in CASES for m in ("sync","async")]
    return {"sdk":genai.__version__,"transport":httpx2.__version__,"cases":rows,
            "sdk_completed":len(rows),"independent_matches":sum(r["matched"] for r in rows)}

if __name__=="__main__":print(json.dumps(asyncio.run(main()),sort_keys=True,indent=2))
