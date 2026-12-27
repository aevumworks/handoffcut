"""Public Chat Completions consumption vs independently authored fixture text."""
import asyncio
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import openai
import httpx2


def digest(value):
    return hashlib.sha256(value.encode("utf8")).hexdigest()


def event(content, finish=None):
    data={"id":"fixture","object":"chat.completion.chunk","created":1,"model":"fixture",
          "choices":[{"index":0,"delta":{} if content is None else {"content":content},"finish_reason":finish}]}
    return ("data: "+json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n\n").encode("utf8")


FIRST="你好🌍"
SECOND="\u0301 · final"
BODY=event(FIRST)+event(SECOND)+event(None,"stop")+b"data: [DONE]\n\n"
CASES={"ordinary":BODY,"leading_bom":b"\xef\xbb\xbf"+BODY,
       "comment_before_bom":b": heartbeat\n\n\xef\xbb\xbf"+BODY}
# SSE permits a leading BOM, but not a BOM embedded in a later field name.
EXPECTED={"ordinary":FIRST+SECOND,"leading_bom":FIRST+SECOND,"comment_before_bom":SECOND}


class Sync(httpx2.SyncByteStream):
    def __init__(self,parts): self.parts=parts
    def __iter__(self): yield from self.parts


class Async(httpx2.AsyncByteStream):
    def __init__(self,parts):self.parts=parts
    async def __aiter__(self):
        for part in self.parts:yield part


ROOT=Path(__file__).resolve().parents[1]


def gate(events,expected,content):
    # Keep a fixed admitted fictional receiver export in both modes to
    # isolate stream observation loss; not evidence of a real delivery.
    approved=json.loads((ROOT/"examples/stream-settlement-approved.json").read_text())
    observed={"operation":approved["stream"]["operation"],
              "requestSha256":approved["stream"]["requestSha256"],
              "lifecycle":"iteration_returned","events":events}
    if content:approved["stream"]["expectedTextSha256"]=[digest(expected)]
    with TemporaryDirectory() as tmp:
        root=Path(tmp);a=root/"a.json";b=root/"b.json"
        a.write_text(json.dumps(approved),encoding="utf8");b.write_text(json.dumps(observed),encoding="utf8")
        run=subprocess.run(["node",str(ROOT/"cli.mjs"),"stream-settlement-gate",str(a),str(b),
                            str(ROOT/"examples/stream-settlement-receiver.json")],capture_output=True,text=True,timeout=15)
        result=json.loads(run.stdout)
        if run.returncode!=int(not result["matched"]):raise RuntimeError("inconsistent gate")
    return result["matched"]


def project(events,expected):
    chunks=[c.delta.content for e in events for c in e.choices if c.delta.content is not None]
    finishes=[c.finish_reason for e in events for c in e.choices if c.finish_reason is not None]
    text="".join(chunks)
    plain=[{"index":c.index,"finish_reason":c.finish_reason} for e in events for c in e.choices]
    enriched=[{"index":c.index,"finish_reason":c.finish_reason,"content":c.delta.content} for e in events for c in e.choices]
    return {"event_count":len(events),"terminal_matches":finishes==["stop"],
            "expected_text_sha256":digest(expected),"observed_text_sha256":digest(text),"text_matches":text==expected,
            "legacy_gate":gate(plain,expected,False),"content_gate":gate(enriched,expected,True)}


def sync(parts,expected):
    def serve(req):
        return httpx2.Response(200,headers={"Content-Type":"text/event-stream"},stream=Sync(parts))
    with openai.OpenAI(api_key="synthetic-no-api",base_url="http://127.0.0.1:1/v1",
                       http_client=httpx2.Client(transport=httpx2.MockTransport(serve))) as client:
        with client.chat.completions.create(model="fixture",messages=[{"role":"user","content":"fictional"}],stream=True) as stream:
            return project(list(stream),expected)


async def asynchronous(parts,expected):
    async def serve(req):
        return httpx2.Response(200,headers={"Content-Type":"text/event-stream"},stream=Async(parts))
    async with openai.AsyncOpenAI(api_key="synthetic-no-api",base_url="http://127.0.0.1:1/v1",
                                http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(serve))) as client:
        async with await client.chat.completions.create(model="fixture",messages=[{"role":"user","content":"fictional"}],stream=True) as stream:
            return project([e async for e in stream],expected)


async def main():
    results={};wire={}
    for name,body in CASES.items():
        projected=subprocess.run(["node",str(ROOT/"cli.mjs"),"wire-chat-text","-","1"],
                                 input=body,capture_output=True,timeout=15)
        if name=="comment_before_bom":
            if projected.returncode!=2 or projected.stdout:raise RuntimeError("malformed post-comment BOM accepted")
            wire[name]={"available":False}
        else:
            if projected.returncode!=0:raise RuntimeError("valid wire unavailable")
            evidence=json.loads(projected.stdout)
            if evidence["expectedTextSha256"]!=[digest(EXPECTED[name])]:raise RuntimeError("wire oracle differs from independently authored text")
            wire[name]={"available":True,**evidence}
        controls={}
        for size in (1,7,len(body)):
            parts=[body[i:i+size] for i in range(0,len(body),size)]
            controls[str(size)]={"sync":sync(parts,EXPECTED[name]),
                                 "async":await asynchronous(parts,EXPECTED[name])}
        results[name]=controls
    return {"sdk":openai.__version__,"httpx2":httpx2.__version__,"live_requests":0,"cases":results,"independent_wire_projection":wire}


if __name__=="__main__":
    print(json.dumps(asyncio.run(main()),sort_keys=True,indent=2))
