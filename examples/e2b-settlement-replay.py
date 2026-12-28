"""Actual SDK 0.28.0 lifecycle; fake E2B module, no external sandbox."""
import asyncio
import hashlib
import json
import logging
import sys
import types
from importlib.metadata import version
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sandbox_settlement_receipt import review
registry={}
mode={}
class FakeAsyncSandbox:
    def __init__(self):
        self.sandbox_id="synthetic-sandbox"
        self.kill_calls=0
        self.pause_calls=0
        registry[self.sandbox_id]="running"
    @classmethod
    async def create(cls,**kwargs):return cls()
    async def kill(self):
        self.kill_calls+=1
        if mode["kill"]=="raise":raise RuntimeError("fictional kill failure")
        if mode["kill"]=="false":return False
        registry[self.sandbox_id]="terminated";return True
    async def pause(self):
        self.pause_calls+=1
        if mode["pause"]=="raise":raise RuntimeError("fictional pause failure")
        if mode["pause"]=="false":return False
        registry[self.sandbox_id]="paused";return True
    async def is_running(self,request_timeout=None):
        return registry[self.sandbox_id]=="running"
fake=types.ModuleType("e2b")
fake.AsyncSandbox=FakeAsyncSandbox
sys.modules["e2b"]=fake
from agents.extensions.sandbox.e2b import E2BSandboxClient,E2BSandboxClientOptions,E2BSandboxType
from agents.extensions.sandbox.e2b import sandbox as source
PIN="abe1c7fafe4aa804ef6f8ed55d27b5da0f13fc0ca0d8cdcf5a4da8550c4169d4"
if version("openai-agents")!="0.28.0" or hashlib.sha256(Path(source.__file__).read_bytes()).hexdigest()!=PIN:
    raise RuntimeError("SDK source pin")
# Reporter-proposed shutdown call, preserving its best-effort exception policy.
async def candidate(client,session):
    inner=session._inner
    if not isinstance(inner,source.E2BSandboxSession):
        raise TypeError("wrong session")
    try:await inner.shutdown()
    except Exception as e:source.log_tool_action_warning(source.logger,"Shutdown failed during delete (non-fatal)",e)
    return session

async def main():
    logging.disable(logging.CRITICAL)
    rows=[]
    for name,pause,pk,kk,allowed in [
        ("terminate_ok",False,"ok","ok",["terminated"]),
        ("pause_ok",True,"ok","ok",["paused"]),
        ("kill_raises",False,"ok","raise",["terminated"]),
        ("kill_false",False,"ok","false",["terminated"]),
        ("pause_false",True,"false","ok",["paused"]),
        ("pause_fallback_not_allowed",True,"raise","ok",["paused"]),
        ("pause_fallback_allowed",True,"raise","ok",["paused","terminated"]),
        ("pause_and_kill_raise",True,"raise","raise",["paused","terminated"]),
        ("pause_fallback_kill_false",True,"raise","false",["paused","terminated"]),
    ]:
        row={"case":name}
        for label in ("baseline","candidate"):
            mode.update(pause=pk,kill=kk)
            client=E2BSandboxClient()
            session=await client.create(options=E2BSandboxClientOptions(sandbox_type=E2BSandboxType.E2B,pause_on_exit=pause))
            sb=session._inner._sandbox
            returned=await (client.delete(session) if label=="baseline" else candidate(client,session))
            c={"schema":"handoffcut.sandbox-settlement.v1","resource_id":sb.sandbox_id,"allowed_terminal_states":allowed}
            # Separate fixture registry, not the actual delete return or running boolean.
            o={"resource_id":sb.sandbox_id,"state":registry[sb.sandbox_id],"verified_after_attempt":True}
            row[label]={"returned_same":returned is session,
                        "is_running":await sb.is_running(),"kill_calls":sb.kill_calls,
                        "pause_calls":sb.pause_calls,**review(c,o)}
        rows.append(row)
    assert all(not r["baseline"]["matched"] for r in rows)
    assert [r["case"] for r in rows if r["candidate"]["matched"]]==["terminate_ok","pause_ok","pause_fallback_allowed"]
    print(json.dumps({"sdk":"0.28.0","source_sha256":PIN,"external_provider_called":False,"cases":rows},indent=2))
if __name__=="__main__":asyncio.run(main())
