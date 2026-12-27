"""Cold-process diagnostic for typed SDK event fallback; no live API."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import threading
import httpx2
import openai


def run(threads):
    def event(status,i):
        typ="response.created" if i==0 else "response.completed"
        response={"id":"fixture-response","object":"response","created_at":0,"status":status,
                  "model":"fixture","output":[],"parallel_tool_calls":True,"tool_choice":"auto","tools":[],
                  "text":{"format":{"type":"json_schema","name":"fixture","strict":True}}}
        return {"type":typ,"sequence_number":i,"response":response}
    body="".join("event: "+e["type"]+"\ndata: "+json.dumps(e)+"\n\n"
                 for e in (event("in_progress",0),event("completed",1))).encode()
    barrier=threading.Barrier(threads)
    def worker(i):
        def serve(req):
            return httpx2.Response(200,headers={"content-type":"text/event-stream"},content=body)
        with openai.OpenAI(api_key="fictional",base_url="http://fixture.invalid/v1",max_retries=0,
                   http_client=httpx2.Client(transport=httpx2.MockTransport(serve))) as client:
            barrier.wait(timeout=15)
            with client.responses.create(model="fixture",input="local fictional",stream=True) as stream:
                return [[e.type,type(e).__name__,type(getattr(e,"response",None)).__name__] for e in stream]
    with ThreadPoolExecutor(max_workers=threads) as pool:
        return list(pool.map(worker,range(threads)))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threads",type=int,choices=(1,2,4,8),default=8)
    args=parser.parse_args()
    print(json.dumps(run(args.threads)))
