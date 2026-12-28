import asyncio
import unittest
from session_branch_owner import BranchOwner
from session_branch_receipt import expected


class OwnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancellation_holds_lock_until_effect_settles(self):
        started=asyncio.Event();release=asyncio.Event()
        calls=[]
        class Session:
            async def switch_to_branch(self,branch):
                calls.append("start-"+branch)
                if branch=="A":
                    started.set();await release.wait()
                calls.append("done-"+branch)
        owner=BranchOwner(Session())
        first=asyncio.create_task(owner.switch("A"))
        await started.wait()
        first.cancel()
        second=asyncio.create_task(owner.switch("B"))
        await asyncio.sleep(0);await asyncio.sleep(0)
        first.cancel()
        await asyncio.sleep(0)
        self.assertEqual(calls,["start-A"])
        self.assertFalse(second.done())
        release.set()
        with self.assertRaises(asyncio.CancelledError):await first
        await second
        self.assertEqual(calls,["start-A","done-A","start-B","done-B"])

    async def test_source_mismatch_rejected_before_create(self):
        original=[{"role":"user","content":"a"},{"role":"user","content":"b"}]
        contract=expected("main","child",2,original)
        class Session:
            async def switch_to_branch(self,branch):pass
            async def list_branches(self):return [{"branch_id":"main","is_current":True}]
            async def get_items(self,branch_id):return [{"role":"user","content":"different"},{"role":"user","content":"b"}]
            async def create_branch_from_turn(self,*args):raise AssertionError("must not admit")
        with self.assertRaisesRegex(ValueError,"source changed"):
            await BranchOwner(Session()).create(contract)
