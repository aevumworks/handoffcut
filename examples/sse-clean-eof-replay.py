"""Replay identical fictional SSE bytes using real Node and Python SDK decoders."""
import asyncio
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess


def fixtures():
    delta='data: {"type":"response.output_text.delta","delta":"hello"}\n\n'
    terminal='data: {"type":"response.completed","response":{"id":"demo-1","status":"completed","output":[]}}'
    good=delta+terminal+"\n\n"
    return [
        {"name":"proper_lf","wire":good,"interrupted":False,"wire_terminal":True},
        {"name":"proper_crlf","wire":good.replace("\n","\r\n"),"interrupted":False,"wire_terminal":True},
        {"name":"one_lf","wire":delta+terminal+"\n","interrupted":False,"wire_terminal":False},
        {"name":"no_lf","wire":delta+terminal,"interrupted":False,"wire_terminal":False},
        {"name":"heartbeat_only","wire":delta+": heartbeat\n\n","interrupted":False,"wire_terminal":False},
        {"name":"interrupted_no_lf","wire":delta+terminal,"interrupted":True,"wire_terminal":False},
    ]


def partitions(body):
    yield [body]
    for i in range(1,len(body)):yield [body[:i],body[i:]]
    yield [body[i:i+1] for i in range(len(body))]


class Interrupted(RuntimeError):pass


def sync_parts(parts,interrupted):
    yield from parts
    if interrupted:raise Interrupted("synthetic interrupted read")


async def async_parts(parts,interrupted):
    for part in parts:yield part
    if interrupted:raise Interrupted("synthetic interrupted read")


def summarize(keys):
    return {"partitions":sum(keys.values()),"results":[
        {"eventTypes":list(events),"error":error,"count":count}
        for (events,error),count in sorted(keys.items())]}


async def python_replay(fixtures_):
    from openai._streaming import SSEDecoder
    import openai
    out={}
    for case in fixtures_:
        body=case["wire"].encode();views=(Counter(),Counter())
        for parts in partitions(body):
            types=[];error=False
            try:
                for e in SSEDecoder().iter_bytes(sync_parts(parts,case["interrupted"])):
                    if e.data:types.append(json.loads(e.data)["type"])
            except Interrupted:error=True
            views[0][tuple(types),error]+=1
            types=[];error=False
            try:
                async for e in SSEDecoder().aiter_bytes(async_parts(parts,case["interrupted"])):
                    if e.data:types.append(json.loads(e.data)["type"])
            except Interrupted:error=True
            views[1][tuple(types),error]+=1
        out[case["name"]]={"sync":summarize(views[0]),"async":summarize(views[1])}
    return {"version":openai.__version__,"fixtures":out}


def replay():
    source=fixtures()
    py=asyncio.run(python_replay(source))
    p=subprocess.run(["node",str(Path(__file__).with_name("sse-clean-eof-node.mjs"))],
        input=json.dumps(source),text=True,capture_output=True,timeout=120,check=True)
    node=json.loads(p.stdout)
    rows={}
    for case in source:
        key=case["name"];body=case["wire"].encode()
        # Independent simple control for these authored ASCII fixtures;
        # not a general wire parser.
        assert case["wire_terminal"] == ('"type":"response.completed"' in case["wire"]
                                         and case["wire"].endswith(("\n\n","\r\n\r\n")))
        rows[key]={"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest(),
                  "wire_delimited_terminal":case["wire_terminal"],"interrupted":case["interrupted"],
                  "node":node["fixtures"][key],"python":py["fixtures"][key]}
    return {"scope":"synthetic_sse_decoder_eof_only","node_sdk":node["version"],
            "python_sdk":py["version"],"cases":rows}


if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
