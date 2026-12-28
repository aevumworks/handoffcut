"""Controlled actual SDK same-handle interleave; cooperative owner comparison."""
import asyncio
import json
from pathlib import Path
import sys
from importlib.metadata import version
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agents.extensions.memory import AdvancedSQLiteSession
from session_branch_receipt import expected,assess
from session_branch_owner import BranchOwner

SOURCE=[{"role":"user","content":"first"},{"role":"assistant","content":"answer"},{"role":"user","content":"target"}]

async def active(s):
    return next(x["branch_id"] for x in await s.list_branches() if x["is_current"])

async def setup():
    s=AdvancedSQLiteSession(session_id="fictional",create_tables=True)
    await s.add_items(SOURCE)
    await s.create_branch_from_turn(1,"other")
    await s.add_items(SOURCE)
    await s.switch_to_branch("main")
    return s

async def unsafe():
    s=await setup();contract=expected("main","child",2,SOURCE)
    captured=asyncio.Event();switched=asyncio.Event()
    try:
        async def create():
            parent=await active(s);before=await s.get_items()
            captured.set();await switched.wait()
            true_parent=await active(s)
            child=await s.create_branch_from_turn(2,"child")
            obs={"parent_before":parent,"source_before":before,"requested_turn":2,
                 "child_after":child,"child_items":await s.get_items(),
                 "source_after":await s.get_items(branch_id="main"),"returned":True}
            return {"captured_parent":parent,"actual_parent":true_parent,
                    "stale_receipt":assess(contract,obs),
                    "grounded_receipt":assess(contract,dict(obs,parent_before=true_parent))}
        async def switch():
            await captured.wait();await s.switch_to_branch("other");switched.set()
        result,_=await asyncio.gather(create(),switch())
        return result
    finally:s.close()


async def safe():
    s=await setup();contract=expected("main","child",2,SOURCE)
    captured=asyncio.Event();switch_requested=asyncio.Event();released=asyncio.Event()
    class Instrumented:
        def __init__(self):self.once=True;self.actual_parent=None
        def __getattr__(self,name):return getattr(s,name)
        async def get_items(self,*args,**kwargs):
            result=await s.get_items(*args,**kwargs)
            if self.once:
                self.once=False;captured.set()
                await switch_requested.wait()
                # The competing switch has been requested but owner holds lock.
                assert await active(s)=="main"
                released.set()
            return result
        async def create_branch_from_turn(self,*args):
            self.actual_parent=await active(s)
            return await s.create_branch_from_turn(*args)
    observed=Instrumented();owner=BranchOwner(observed)
    try:
        async def switch():
            await captured.wait();switch_requested.set()
            await owner.switch("other")
            assert released.is_set()
        receipt,_=await asyncio.gather(owner.create(contract),switch())
        return {"actual_parent":observed.actual_parent,"receipt":receipt,
                "active_after_competing_switch":await active(s)}
    finally:s.close()

async def main():
    assert version("openai-agents")=="0.30.0"
    a,b=await unsafe(),await safe()
    assert a["actual_parent"]=="other" and a["stale_receipt"]["matched"] and not a["grounded_receipt"]["matched"]
    assert b["actual_parent"]=="main" and b["receipt"]["matched"] and b["active_after_competing_switch"]=="other"
    print(json.dumps({"agents":version("openai-agents"),"unserialized":a,"serialized":b},indent=2,sort_keys=True))

if __name__=="__main__":asyncio.run(main())
