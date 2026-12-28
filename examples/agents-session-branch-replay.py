"""Native offline SDK branch operations with independent expected lineage."""
import asyncio
import json
from pathlib import Path
import sys
from importlib.metadata import version
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agents.extensions.memory import AdvancedSQLiteSession
from session_branch_receipt import assess,expected

SOURCE=[{"role":"user","content":"first"}, {"role":"assistant","content":"answer A"},
        {"role":"user","content":"same target"}]
DIVERGENT=[{"role":"user","content":"first"}, {"role":"assistant","content":"answer B"},
        {"role":"user","content":"same target"}]

async def current(session):
    return next(b["branch_id"] for b in await session.list_branches() if b["is_current"])

async def case(mode):
    session=AdvancedSQLiteSession(session_id="fictional",create_tables=True)
    try:
        await session.add_items(SOURCE)
        contract=expected("main","selected",2,SOURCE)
        if mode=="missing-turn":
            await session.create_branch_from_turn(2,"first-branch")
        elif mode in ("wrong-parent","equal-prefix-wrong-parent"):
            await session.create_branch_from_turn(1,"other")
            await session.add_items(DIVERGENT if mode=="wrong-parent" else SOURCE)
        elif mode=="sibling":
            await session.create_branch_from_turn(2,"first-branch")
            await session.switch_to_branch("main")
        parent=await current(session);actual_source=await session.get_items()
        returned=True
        try:await session.create_branch_from_turn(2,"selected")
        except ValueError:returned=False
        child=await current(session);items=await session.get_items()
        preserved=await session.get_items(branch_id="main")
        obs={"parent_before":parent,"source_before":actual_source,"requested_turn":2,
             "child_after":child,"child_items":items,"source_after":preserved,"returned":returned}
        result=assess(contract,obs)
        return {"mode":mode,"sdk_returned":returned,"source_unchanged":preserved==SOURCE,
                "prefix_count_matches":len(items)==2,"receipt":result}
    finally:session.close()

async def main():
    assert version("openai-agents")=="0.30.0"
    rows=[await case(x) for x in ("direct","sibling","missing-turn","wrong-parent","equal-prefix-wrong-parent")]
    assert [r["receipt"]["matched"] for r in rows]==[True,True,False,False,False]
    assert rows[3]["sdk_returned"] and rows[3]["prefix_count_matches"]
    assert rows[4]["receipt"]["reasons"]==["wrong_parent"]
    assert all(r["source_unchanged"] for r in rows)
    print(json.dumps({"agents":version("openai-agents"),"cases":rows},indent=2,sort_keys=True))

if __name__=="__main__":asyncio.run(main())
