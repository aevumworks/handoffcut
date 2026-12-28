"""Local-only actual candidate transport option and safe failure projection."""
import asyncio
import json
import logging
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from importlib.metadata import version

for key in ("HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","http_proxy","https_proxy","all_proxy"):
    os.environ.pop(key,None)
import httpx2
from agents.mcp import MCPServerStreamableHttp
from agents.mcp import server as sdk
from mcp.client.streamable_http import streamable_http_client
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mcp_failure_projection import project

logging.disable(logging.CRITICAL)
# Invented canaries only; never actual credentials. Publish booleans, not strings.
HEADER="fictional-local-header"
QUERY="fictional-local-query"

def observe_canary(error):
    seen=set();stack=[error];header=query=False
    while stack and len(seen)<64:
        x=stack.pop()
        if id(x) in seen:continue
        seen.add(id(x))
        if isinstance(x,httpx2.RequestError):
            try:
                request=x.request
                header|=HEADER in request.headers.get("authorization","")
                query|=QUERY in str(request.url)
            except RuntimeError:pass
        if isinstance(x,BaseExceptionGroup):stack.extend(x.exceptions[:64])
        if x.__cause__ is not None:stack.append(x.__cause__)
        if x.__context__ is not None:stack.append(x.__context__)
    return {"header_in_request_chain":header,"query_in_request_chain":query}


async def trial(keep_open):
    original=sdk.streamable_http_client_v2
    def candidate(url,*,http_client,terminate_on_close):
        return streamable_http_client(url,http_client=http_client,
            terminate_on_close=terminate_on_close,keep_open_on_network_error=True)
    if keep_open:sdk.streamable_http_client_v2=candidate
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ledger=Path(tmp)/"ledger"
            with socket.socket() as s:
                s.bind(("127.0.0.1",0));port=s.getsockname()[1]
            url=f"http://127.0.0.1:{port}/mcp?marker={QUERY}"
            processes=[]
            async def start():
                p=subprocess.Popen([sys.executable,str(Path(__file__).with_name("openai-mcp-generation-replay.py")),
                    "server",str(port),str(ledger)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                processes.append(p)
                async with httpx2.AsyncClient(timeout=0.5,trust_env=False) as c:
                    for _ in range(120):
                        if p.poll() is not None:raise RuntimeError("server stopped")
                        try:await c.get(url);return p
                        except httpx2.HTTPError:await asyncio.sleep(.05)
                raise RuntimeError("server not ready")
            async def call(server,op):
                try:
                    r=await asyncio.wait_for(server.call_tool("record",{"operation":op}),timeout=10)
                    return {"returned":r.content[0].text==op}
                except Exception as e:
                    proof=project(e,phase="call")
                    assert HEADER not in json.dumps(proof) and QUERY not in json.dumps(proof)
                    return {"returned":False,"request_canaries":observe_canary(e),"projection":proof}
            try:
                p=await start()
                params={"url":url,"headers":{"Authorization":"Bearer "+HEADER}}
                async with MCPServerStreamableHttp(params=params,max_retry_attempts=0) as server:
                    before=await call(server,"before")
                    p.kill();await asyncio.to_thread(p.wait,5)
                    down=await call(server,"down")
                    p=await start()
                    after=await call(server,"after")
                    try:
                        listed=[t.name for t in await asyncio.wait_for(server.list_tools(),timeout=10)]==["record"]
                    except Exception:listed=False
                p.kill();await asyncio.to_thread(p.wait,5)
                try:
                    async with MCPServerStreamableHttp(params=params,max_retry_attempts=0):pass
                    initial={"unexpected_success":True}
                except Exception as e:
                    initial={"projection":project(e,phase="connect"),"request_canaries":observe_canary(e)}
                return {"keep_open":keep_open,"before":before,"down":down,"after":after,
                        "list_returned":listed,"initial_connection_failure":initial,
                        "fictional_effects":ledger.read_text().splitlines()}
            finally:
                for p in processes:
                    if p.poll() is None:p.kill()
                    p.wait(timeout=5)
    finally:sdk.streamable_http_client_v2=original


async def main():
    assert version("openai-agents")=="0.30.0" and version("mcp")=="2.4.1"
    result=[await trial(False),await trial(True)]
    assert result[0]["before"]["returned"] and result[1]["before"]["returned"]
    assert not result[0]["down"]["returned"] and not result[1]["down"]["returned"]
    old,new=result
    assert not old["after"]["returned"] and not old["list_returned"]
    assert new["after"]["returned"] and new["list_returned"]
    assert old["fictional_effects"]==["before"] and new["fictional_effects"]==["before","after"]
    assert all(new["down"]["request_canaries"].values())
    assert all(new["initial_connection_failure"]["request_canaries"].values())
    assert "exception_group" in new["initial_connection_failure"]["projection"]["categories"]
    return {"agents":version("openai-agents"),"mcp":version("mcp"),"trials":result}

if __name__=="__main__":print(json.dumps(asyncio.run(main()),indent=2,sort_keys=True))
