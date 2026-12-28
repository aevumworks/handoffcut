"""Actual localhost MCP restart and an intentionally lost response after a fictional effect."""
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

if len(sys.argv)>1 and sys.argv[1]=="server":
    from mcp.server.mcpserver import MCPServer
    port=int(sys.argv[2]); ledger=Path(sys.argv[3])
    app=MCPServer("fictional-local")
    @app.tool()
    async def record(operation: str, drop: bool=False) -> str:
        # Invented effect; durable enough for this process-exit fixture.
        with ledger.open("a",encoding="utf8") as f:
            f.write(operation+"\n")
            f.flush()
            os.fsync(f.fileno())
        if drop:
            os._exit(0)
        return operation
    app.run("streamable-http",host="127.0.0.1",port=port)
    raise SystemExit()

# This fixture never connects outside loopback. Do not inherit proxy settings.
for env_key in ("HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","http_proxy","https_proxy","all_proxy"):
    os.environ.pop(env_key,None)
import httpx2
from agents.mcp import MCPServerStreamableHttp
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mcp_generation_fence import GenerationFence

logging.disable(logging.CRITICAL)


async def main():
    assert version("openai-agents")=="0.30.0" and version("mcp")=="2.4.1"
    with tempfile.TemporaryDirectory() as tmp:
        ledger=Path(tmp)/"fictional.log"
        with socket.socket() as s:
            s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        url=f"http://127.0.0.1:{port}/mcp"
        processes=[]
        async def start():
            p=subprocess.Popen([sys.executable,__file__,"server",str(port),str(ledger)],
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            processes.append(p)
            async with httpx2.AsyncClient(timeout=0.5,trust_env=False) as c:
                for _ in range(120):
                    if p.poll() is not None:raise RuntimeError("server stopped during startup")
                    try:await c.get(url);return p
                    except httpx2.HTTPError:await asyncio.sleep(0.05)
            raise RuntimeError("server not ready")

        async def call(server,op,drop=False):
            try:
                result=await asyncio.wait_for(server.call_tool("record",{"operation":op,"drop":drop}),timeout=10)
                return "returned" if result.content[0].text==op else "wrong"
            except Exception:
                return "failed"

        async def list_tools(server):
            try:
                return "returned" if [t.name for t in await asyncio.wait_for(server.list_tools(),timeout=10)]==["record"] else "wrong"
            except Exception:
                return "failed"

        try:
            p=await start()
            stages=[]
            fence=GenerationFence()
            # Exactly the application-level call once; no retry of uncertain work.
            async with MCPServerStreamableHttp(params={"url":url},max_retry_attempts=0) as old:
                fence.connected()
                before=fence.admit("before")
                before_result=await call(old,"before")
                stages.append(["generation-1","before",before_result])
                assert before_result=="returned" and fence.returned(before)
                lost=fence.admit("lost")
                stages.append(["generation-1","lost",await call(old,"lost",True)])
                fence.disconnected()
                await asyncio.to_thread(p.wait,5)
                stages.append(["generation-1","while-down",await call(old,"while-down")])
                p=await start()
                stages.append(["generation-1","after-restart",await call(old,"old-after")])
                stages.append(["generation-1","list",await list_tools(old)])
            # A fresh explicit connection, no replay of the failed operation.
            async with MCPServerStreamableHttp(params={"url":url},max_retry_attempts=0) as new:
                fence.connected()
                assert not fence.returned(lost)
                stages.append(["generation-2","list",await list_tools(new)])
                token=fence.admit("new-operation")
                result=await call(new,"new-operation")
                stages.append(["generation-2","new-operation",result])
                assert result=="returned" and fence.returned(token)
            fence.disconnected()
            recorded=ledger.read_text(encoding="utf8").splitlines()
            assert [r[-1] for r in stages]==["returned","failed","failed","failed","failed","returned","returned"]
            assert recorded==["before","lost","new-operation"],recorded
            return {"agents":version("openai-agents"),"mcp":version("mcp"),
                    "calls":stages,"independent_fictional_effects":recorded,
                    "lost_response_replayed":False,"fence":fence.receipt()}
        finally:
            for p in processes:
                if p.poll() is None:p.kill()
                p.wait(timeout=5)


if __name__=="__main__":
    print(json.dumps(asyncio.run(main()),sort_keys=True,indent=2))
