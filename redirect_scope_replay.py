"""Real HTTP client redirect behavior on fictional MockTransport requests only."""
import argparse,asyncio,itertools,json
from redirect_scope_receipt import admitted
ORIGIN="https://owned.example.invalid"
TARGETS={"same-relative":"/done","same-absolute":ORIGIN+"/done","same-default-port":ORIGIN+":443/done",
         "other-host":"https://other.example.invalid/done","other-port":ORIGIN+":444/done",
         "other-scheme":"http://owned.example.invalid/done","other-network-path":"//other.example.invalid/done"}
class ScopeStop(Exception):pass

async def run(module_name):
    h=__import__(module_name);rows=[]
    for status,(name,target),mode,guard in itertools.product((301,302,303,307,308),TARGETS.items(),("sync","async"),(False,True)):
        requests=[];refusals=[]
        def receiver(request):
            url=str(request.url)
            if guard and not admitted(url,ORIGIN):
                refusals.append(url);raise ScopeStop()
            requests.append(url)
            if request.url.path=="/start":return h.Response(status,headers={"location":target})
            return h.Response(200,content=b"synthetic")
        result="ok"
        try:
            if mode=="sync":
                with h.Client(transport=h.MockTransport(receiver),follow_redirects=True,trust_env=False) as client:
                    client.get(ORIGIN+"/start")
            else:
                async def mock(request):return receiver(request)
                async with h.AsyncClient(transport=h.MockTransport(mock),follow_redirects=True,trust_env=False) as client:
                    await client.get(ORIGIN+"/start")
        except ScopeStop:result="scope_refused"
        rows.append({"status":status,"case":name,"mode":mode,"guard":guard,"result":result,
                     "receiver_requests":len(requests),"outside_received":sum(not admitted(url,ORIGIN) for url in requests),"refused":len(refusals)})
    return {"module":module_name,"version":h.__version__,"cases":len(rows),"unguarded_outside":sum(r["outside_received"] for r in rows if not r["guard"]),"guarded_outside":sum(r["outside_received"] for r in rows if r["guard"]),"guarded_refusals":sum(r["refused"] for r in rows if r["guard"]),"guarded_same_success":sum(r["guard"] and r["result"]=="ok" for r in rows),"rows":rows}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("module",choices=("httpx","httpx2"));a=p.parse_args();print(json.dumps(asyncio.run(run(a.module)),sort_keys=True,separators=(",",":")))
