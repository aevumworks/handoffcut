"""Actual SDK local MockTransport: identical filename is not a job identity."""
import asyncio
import hashlib
import json
from email.parser import BytesParser
from email import policy
import httpx2
import openai
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from upload_ack_mapping_receipt import review,sha

JOBS=[("job-a","report.txt",b"distinct-a"),
      ("job-b","report.txt",b"distinct-b"),
      ("job-c","report.txt",b"distinct-a"),
      ("job-d","other.txt",b"distinct-d")]


def digest(data):return hashlib.sha256(data).hexdigest()


async def trial(mode,limit,reverse,partial=False):
    source=[JOBS[0],JOBS[2],JOBS[1],JOBS[3]] if partial else (JOBS[::-1] if reverse else JOBS)
    approved={i:(name,digest(data)) for i,name,data in source}
    independently_observed={};journal={};seen_name={};seen_digest={};ordinal=0
    admitted=set();active=set();failed=False;both_parsed=asyncio.Event()
    never_release=asyncio.Event();all_admitted=asyncio.Event();sem=asyncio.Semaphore(limit)
    returned_error=False
    async def handler(req):
        nonlocal ordinal
        if (req.url.host,req.url.path,req.method)!=("fixture.invalid","/v1/files","POST"):
            raise ValueError("unexpected mocked route")
        body=await req.aread()
        msg=BytesParser(policy=policy.default).parsebytes(
            b"Content-Type: "+req.headers["content-type"].encode()+b"\r\nMIME-Version: 1.0\r\n\r\n"+body)
        parts=[p for p in msg.iter_parts() if p.get_param("name",header="content-disposition")=="file"]
        if len(parts)!=1:raise ValueError("expected one file")
        part=parts[0];job=req.headers["X-Fixture-Job"]
        if job in admitted or (part.get_filename(),digest(part.get_payload(decode=True)))!=approved[job]:
            raise ValueError("mock fixture identity does not match")
        admitted.add(job);active.add(job)
        if len(admitted)==len(source):all_admitted.set()
        ordinal+=1;file_id=f"file-{ordinal}"
        try:
            if partial and job=="job-b":
                await both_parsed.wait()
                if limit==4:await all_admitted.wait()
                return httpx2.Response(400,json={"error":{"message":"fictional third upload rejected"}})
            if partial and job=="job-d":
                await never_release.wait()
            independently_observed[job]=file_id
            return httpx2.Response(200,json={"id":file_id,"object":"file","bytes":len(part.get_payload(decode=True)),
                "created_at":1,"filename":part.get_filename(),"purpose":"assistants","status":"processed"})
        finally:
            active.remove(job)
    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler),trust_env=False) as http:
        async with openai.AsyncOpenAI(api_key="fictional",base_url="https://fixture.invalid/v1",max_retries=0,http_client=http) as client:
            async def worker(job,name,data):
                nonlocal failed
                async with sem:
                    if failed:return
                    try:
                        f=await client.files.create(file=(name,data,"text/plain"),purpose="assistants",
                            extra_headers={"X-Fixture-Job":job})
                        # Header is only independent local mock observation, not provider feature.
                        journal[job]=f.id
                        seen_name[name]=f.id;seen_digest[digest(data)]=f.id
                        if {"job-a","job-c"}<=journal.keys():both_parsed.set()
                    except BaseException:
                        failed=True
                        raise
            tasks=[asyncio.create_task(worker(*j)) for j in source]
            try:
                await asyncio.wait_for(asyncio.gather(*tasks),10)
            except openai.BadRequestError:
                returned_error=True;failed=True
                for task in tasks:task.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
            if active or returned_error!=partial:raise ValueError("local caller boundary differs")
    if independently_observed!=journal or (partial and set(journal)!={"job-a","job-c"}):raise ValueError("caller job ownership differs")
    if mode=="filename":
        projected={job:seen_name[name] for job,(name,h) in approved.items() if job in journal}
    elif mode=="digest":
        projected={job:seen_digest[h] for job,(name,h) in approved.items() if job in journal}
    else:projected=journal
    def raw(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
    roster=raw({"input_ids":sorted(approved)})
    evidence=raw({"trace_complete":True,"reference":independently_observed,"caller_at_return":projected,"caller_final":projected})
    try:
        receipt=review(roster,evidence,sha(roster))
        receipt_status="match" if receipt["matched"] else "different"
    except ValueError:receipt_status="unavailable"
    if receipt_status!=("match" if mode=="explicit_job" else "unavailable"):raise ValueError("ack receipt differs")
    return {"receipt_status":receipt_status,"mode":mode,"concurrency":limit,"reverse":reverse,"partial_failure":partial,"received":len(independently_observed),
            "admitted":len(admitted),"caller_error":returned_error,
            "distinct_names":len(seen_name),"distinct_digests":len(seen_digest),
            "unique_returned_ids":len(set(projected.values())),
            "wrong_job_bindings":sum(projected[k]!=v for k,v in independently_observed.items()),
            "exact":projected==independently_observed,"network_requests":0}

async def main():
    if (openai.__version__,httpx2.__version__)!=("3.76.1","2.18.2"):raise ValueError("pinned SDK")
    rows=[await trial(mode,limit,reverse) for mode in ("filename","digest","explicit_job") for limit in (1,4) for reverse in (False,True)]
    rows.extend([await trial(mode,limit,False,True) for mode in ("filename","digest","explicit_job") for limit in (1,4)])
    for r in rows:
        expected=(1 if r["partial_failure"] and r["mode"]!="explicit_job" else 2 if r["mode"]=="filename" else 1 if r["mode"]=="digest" else 0)
        if r["wrong_job_bindings"]!=expected:raise ValueError("fixture identity control differs")
    print(json.dumps(rows,indent=2,sort_keys=True))

if __name__=="__main__":asyncio.run(main())
